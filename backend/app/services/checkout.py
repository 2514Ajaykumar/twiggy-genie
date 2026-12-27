import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem, Order, OrderItem, OrderStatusEvent
from app.models.confirmation import CheckoutApproval, CheckoutConfirmation
from app.models.user import User, UserProfile
from app.services.eta import simulated_eta_minutes
from app.services.safety import normalize_allergens, validate_dish


class CheckoutError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 409, extra: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.extra = extra or {}


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def invalidate_cart_confirmations(db: Session, cart_id=None, user_id=None) -> None:
    now = datetime.now(timezone.utc)
    query = db.query(CheckoutConfirmation).filter(
        CheckoutConfirmation.consumed_at.is_(None),
        CheckoutConfirmation.invalidated_at.is_(None),
    )
    if cart_id is not None:
        query = query.filter(CheckoutConfirmation.cart_id == cart_id)
    if user_id is not None:
        query = query.filter(CheckoutConfirmation.user_id == user_id)
    query.update({CheckoutConfirmation.invalidated_at: now}, synchronize_session=False)


def _lock_checkout(db, user):
    # Mutations lock the cart or profile before invalidating confirmation rows.
    # Take the same locks first, refreshing any objects already in the identity map.
    row = (db.query(Cart, UserProfile)
           .join(UserProfile, UserProfile.user_id == Cart.user_id)
           .filter(Cart.user_id == user.id, Cart.active.is_(True))
           .populate_existing().with_for_update(of=(Cart, UserProfile)).first())
    return row if row else (None, None)


def build_checkout_snapshot(db: Session, user: User, cart: Cart, profile: UserProfile) -> dict:
    if cart is None or not cart.active:
        raise CheckoutError("CART_EMPTY", "The active cart is no longer available.", 404)
    rows = db.query(CartItem, Dish, Restaurant).join(Dish, Dish.id == CartItem.dish_id).join(
        Restaurant, Restaurant.id == Dish.restaurant_id
    ).filter(CartItem.cart_id == cart.id).order_by(Dish.id.asc()).all()
    if not rows:
        raise CheckoutError("CART_EMPTY", "The cart is empty.", 409)

    if profile is None:
        raise CheckoutError("CONFIRMATION_REQUIRED", "A profile is required for checkout.", 422)
    if not profile.delivery_address or not 3 <= len(profile.delivery_address.strip()) <= 500:
        raise CheckoutError("CONFIRMATION_REQUIRED", "A valid delivery address is required.", 422)

    items = []
    restaurant_ids = set()
    total = 0
    max_prep = 0
    restaurant = None
    safety = []
    for cart_item, dish, current_restaurant in rows:
        restaurant_ids.add(current_restaurant.id)
        restaurant = current_restaurant
        safety.extend(validate_dish(
            dish,
            current_restaurant,
            profile.diet,
            profile.allergens,
            cart.request_allergens,
            cart_item.quantity,
        ))
        total += dish.price * cart_item.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        items.append({
            "dish_id": dish.id,
            "name": dish.name,
            "restaurant_id": dish.restaurant_id,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
        })
    if len(restaurant_ids) != 1:
        raise CheckoutError("RESTAURANT_CONFLICT", "The cart contains multiple restaurants.", 409)
    if not restaurant.is_open:
        safety.append(type("Result", (), {"code": "RESTAURANT_CLOSED", "message": "This restaurant is closed.", "field": "restaurant_id"})())
    if cart.request_budget is not None and total > cart.request_budget:
        safety.append(type("Result", (), {"code": "BUDGET_EXCEEDED", "message": "Cart exceeds the explicit request budget.", "field": "budget"})())

    codes = {item.code for item in safety}
    blocking = {"DIET_VIOLATION", "ALLERGEN_CONFLICT", "RESTAURANT_CLOSED", "BUDGET_EXCEEDED", "INVALID_QUANTITY", "DISH_NOT_FOUND"}
    if codes & blocking:
        raise CheckoutError(
            next(iter(sorted(codes & blocking))),
            "The cart does not pass current checkout safety checks.",
            422,
            {"validation": [{"code": item.code, "message": item.message} for item in safety]},
        )

    eta = simulated_eta_minutes(
        float(restaurant.lat),
        float(restaurant.lng),
        float(profile.latitude),
        float(profile.longitude),
        max_prep,
    )
    canonical = {
        "user_id": str(user.id),
        "cart_id": str(cart.id),
        "cart_version": cart.version,
        "profile_version": profile.profile_version,
        "items": [
            {"dish_id": item["dish_id"], "quantity": item["quantity"], "unit_price": item["unit_price"]}
            for item in items
        ],
        "total": total,
        "restaurant_ids": sorted(restaurant_ids),
        "delivery_address": " ".join(profile.delivery_address.strip().split()),
        "latitude": str(profile.latitude),
        "longitude": str(profile.longitude),
        "diet": profile.diet,
        "allergens": normalize_allergens(profile.allergens),
        "request_constraints": {
            "allergens": sorted(normalize_allergens(cart.request_allergens)),
            "budget": cart.request_budget,
        },
    }
    fingerprint = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {
        "cart": cart,
        "profile": profile,
        "restaurant": restaurant,
        "items": items,
        "subtotal": total,
        "total": total,
        "estimated_delivery_minutes": eta,
        "safety": [{"code": item.code, "message": item.message, "field": item.field} for item in safety],
        "fingerprint": fingerprint,
        "canonical": canonical,
    }


def preview_order(db: Session, user: User) -> dict:
    try:
        cart, profile = _lock_checkout(db, user)
        if cart is None:
            raise CheckoutError("CART_EMPTY", "The cart is empty.", 409)
        invalidate_cart_confirmations(db, cart_id=cart.id)
        snapshot = build_checkout_snapshot(db, user, cart, profile)
        total = snapshot["total"]
        profile = snapshot["profile"]
        default_overrun = total > profile.default_budget
        high_value = total > 2000
        approval_stage = "NORMAL"
        if default_overrun:
            approval_stage = "DEFAULT_BUDGET_PENDING"
        if high_value:
            approval_stage = "HIGH_VALUE_PENDING"

        confirmation_id = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=get_settings().confirmation_expiry_seconds)
        confirmation = CheckoutConfirmation(
            token_hash=token_hash(confirmation_id),
            user_id=user.id,
            cart_id=cart.id,
            cart_version=snapshot["canonical"]["cart_version"],
            profile_version=snapshot["canonical"]["profile_version"],
            canonical_fingerprint=snapshot["fingerprint"],
            total=total,
            delivery_address=profile.delivery_address,
            request_constraints=snapshot["canonical"]["request_constraints"],
            approval_stage=approval_stage,
            expires_at=expires_at,
        )
        db.add(confirmation)
        db.commit()
        restaurant = snapshot["restaurant"]
        return {
            "confirmation_id": confirmation_id,
            "expires_at": expires_at.isoformat(),
            "cart_id": str(cart.id),
            "cart_version": cart.version,
            "profile_version": profile.profile_version,
            "restaurant": {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
            },
            "items": snapshot["items"],
            "subtotal": snapshot["subtotal"],
            "total": total,
            "delivery_address": profile.delivery_address,
            "simulated_delivery_eta_minutes": snapshot["estimated_delivery_minutes"],
            "safety_passport": {
                "valid": True,
                "checks": snapshot["safety"],
                "declared_allergen_validation_only": True,
            },
            "explicit_budget": {
                "status": "NOT_SET" if cart.request_budget is None else ("EXCEEDED" if cart.request_budget < total else "WITHIN_LIMIT"),
                "amount": cart.request_budget,
            },
            "default_budget": {
                "status": "APPROVAL_REQUIRED" if default_overrun else "WITHIN_LIMIT",
                "amount": profile.default_budget,
                "overrun_amount": max(0, total - profile.default_budget),
            },
            "additional_confirmation": {
                "required": high_value,
                "status": "APPROVAL_REQUIRED" if high_value else "NOT_REQUIRED",
                "threshold": 2000,
            },
        }
    except CheckoutError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def create_approval_challenge(db: Session, user: User, confirmation: CheckoutConfirmation, kind: str) -> tuple[CheckoutApproval, str]:
    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=get_settings().confirmation_expiry_seconds)
    approval = CheckoutApproval(
        token_hash=token_hash(token),
        confirmation_id=confirmation.id,
        user_id=user.id,
        approval_type=kind,
        fingerprint=confirmation.canonical_fingerprint,
        expires_at=expires_at,
    )
    db.add(approval)
    db.flush()
    return approval, token


def _approval_is_satisfied(db: Session, confirmation: CheckoutConfirmation, user: User, kind: str, challenge_id: str | None) -> bool:
    if not challenge_id:
        return False
    approval = db.query(CheckoutApproval).filter(
        CheckoutApproval.token_hash == token_hash(challenge_id),
        CheckoutApproval.confirmation_id == confirmation.id,
        CheckoutApproval.user_id == user.id,
        CheckoutApproval.approval_type == kind,
        CheckoutApproval.fingerprint == confirmation.canonical_fingerprint,
        CheckoutApproval.consumed_at.is_(None),
        CheckoutApproval.invalidated_at.is_(None),
    ).with_for_update().first()
    if approval is None:
        return False
    return approval.approved_at is not None and approval.expires_at > datetime.now(timezone.utc)


def approve_checkout(db: Session, user: User, confirmation_id: str, approval_challenge_id: str) -> dict:
    confirmation = db.query(CheckoutConfirmation).filter(
        CheckoutConfirmation.token_hash == token_hash(confirmation_id)
    ).with_for_update().first()
    if confirmation is None or confirmation.user_id != user.id:
        raise CheckoutError("INVALID_CONFIRMATION", "The confirmation is invalid.", 422)
    now = datetime.now(timezone.utc)
    if confirmation.consumed_at is not None:
        raise CheckoutError("CONFIRMATION_CONSUMED", "The confirmation has already been consumed.", 409)
    if confirmation.invalidated_at is not None:
        raise CheckoutError("STALE_CONFIRMATION", "The confirmation is stale.", 409)
    if confirmation.expires_at <= now:
        raise CheckoutError("CONFIRMATION_EXPIRED", "The confirmation has expired.", 410)

    approval = db.query(CheckoutApproval).filter(
        CheckoutApproval.token_hash == token_hash(approval_challenge_id),
        CheckoutApproval.confirmation_id == confirmation.id,
        CheckoutApproval.user_id == user.id,
        CheckoutApproval.fingerprint == confirmation.canonical_fingerprint,
        CheckoutApproval.consumed_at.is_(None),
        CheckoutApproval.invalidated_at.is_(None),
    ).with_for_update().first()
    if approval is None:
        raise CheckoutError("INVALID_CONFIRMATION", "The approval challenge is invalid.", 422)
    if approval.expires_at <= now:
        raise CheckoutError("CONFIRMATION_EXPIRED", "The approval challenge has expired.", 410)
    if approval.approved_at is not None:
        raise CheckoutError("INVALID_CONFIRMATION", "The approval challenge was already used.", 409)
    approval.approved_at = now
    db.commit()
    return {
        "approved": True,
        "approval_type": approval.approval_type,
        "expires_at": approval.expires_at.isoformat(),
    }


def place_order(db: Session, user: User, confirmation_id: str, approval_challenge_id: str | None = None) -> dict:
    try:
        cart, profile = _lock_checkout(db, user)
        confirmation = db.query(CheckoutConfirmation).filter(
            CheckoutConfirmation.token_hash == token_hash(confirmation_id),
            CheckoutConfirmation.user_id == user.id,
        ).populate_existing().with_for_update().first()
        if confirmation is None or confirmation.user_id != user.id:
            raise CheckoutError("INVALID_CONFIRMATION", "The confirmation is invalid.", 422)
        now = datetime.now(timezone.utc)
        if confirmation.consumed_at is not None:
            extra = {"order_id": str(confirmation.order_id)} if confirmation.order_id else {}
            raise CheckoutError("CONFIRMATION_CONSUMED", "The confirmation has already been consumed.", 409, extra)
        if confirmation.invalidated_at is not None:
            raise CheckoutError("STALE_CONFIRMATION", "The confirmation is stale.", 409)
        if confirmation.expires_at <= now:
            raise CheckoutError("CONFIRMATION_EXPIRED", "The confirmation has expired.", 410)

        if cart is None or cart.id != confirmation.cart_id:
            raise CheckoutError("CART_EMPTY", "The active cart is unavailable.", 409)
        if cart.version != confirmation.cart_version:
            raise CheckoutError("STALE_CONFIRMATION", "The cart changed after preview.", 409)

        snapshot = build_checkout_snapshot(db, user, cart, profile)
        if snapshot["fingerprint"] != confirmation.canonical_fingerprint:
            confirmation.invalidated_at = now
            db.commit()
            raise CheckoutError("STALE_CONFIRMATION", "The checkout snapshot changed.", 409)

        profile = snapshot["profile"]
        total = snapshot["total"]
        if cart.request_budget is not None and total > cart.request_budget:
            raise CheckoutError("BUDGET_EXCEEDED", "The cart exceeds the explicit budget.", 422)

        needs_default = total > profile.default_budget
        needs_high = total > 2000
        # A second challenge must retain the first approved stage for this fingerprint.
        prior_default = needs_high and needs_default and db.query(CheckoutApproval).filter(
            CheckoutApproval.confirmation_id == confirmation.id,
            CheckoutApproval.user_id == user.id,
            CheckoutApproval.fingerprint == confirmation.canonical_fingerprint,
            CheckoutApproval.approval_type == "DEFAULT_BUDGET",
            CheckoutApproval.approved_at.is_not(None),
            CheckoutApproval.consumed_at.is_(None),
            CheckoutApproval.invalidated_at.is_(None),
            CheckoutApproval.expires_at > now,
        ).first()
        if needs_default and not prior_default and not _approval_is_satisfied(db, confirmation, user, "DEFAULT_BUDGET", approval_challenge_id):
            approval, challenge = create_approval_challenge(db, user, confirmation, "DEFAULT_BUDGET")
            db.commit()
            raise CheckoutError(
                "DEFAULT_BUDGET_APPROVAL_REQUIRED",
                "Explicit approval is required for this default-budget overrun.",
                409,
                {
                    "approval_challenge_id": challenge,
                    "overrun_amount": total - profile.default_budget,
                    "expires_at": approval.expires_at.isoformat(),
                    "approval_type": "DEFAULT_BUDGET",
                },
            )
        if needs_high and not _approval_is_satisfied(db, confirmation, user, "HIGH_VALUE", approval_challenge_id):
            approval, challenge = create_approval_challenge(db, user, confirmation, "HIGH_VALUE")
            db.commit()
            raise CheckoutError(
                "HIGH_VALUE_CONFIRMATION_REQUIRED",
                "Additional confirmation is required because the order is above Rs.2000.",
                409,
                {
                    "approval_challenge_id": challenge,
                    "expires_at": approval.expires_at.isoformat(),
                    "approval_type": "HIGH_VALUE",
                },
            )

        restaurant = snapshot["restaurant"]
        order = Order(
            user_id=user.id,
            restaurant_id=restaurant.id,
            status="PLACED",
            total=total,
            delivery_address=profile.delivery_address,
            city=profile.city,
            latitude=profile.latitude,
            longitude=profile.longitude,
            estimated_delivery_minutes=snapshot["estimated_delivery_minutes"],
        )
        db.add(order)
        db.flush()
        locked = {dish.id: dish for dish in db.query(Dish).filter(
            Dish.id.in_([item["dish_id"] for item in snapshot["items"]])
        ).order_by(Dish.id).populate_existing().with_for_update().all()}
        for item in snapshot["items"]:
            dish = locked[item["dish_id"]]
            if dish.price != item["unit_price"]:
                raise CheckoutError("STALE_CONFIRMATION", "Price changed after preview.")
            db.add(OrderItem(
                order_id=order.id,
                original_dish_id=dish.id,
                dish_name=dish.name,
                unit_price=dish.price,
                quantity=item["quantity"],
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                allergens=dish.allergens,
            ))
        db.add(OrderStatusEvent(order_id=order.id, previous_status=None, new_status="PLACED"))
        db.query(CartItem).filter(CartItem.cart_id == cart.id).delete(synchronize_session=False)
        cart.active = False
        cart.restaurant_id = None
        confirmation.consumed_at = now
        confirmation.order_id = order.id
        if approval_challenge_id:
            approvals = db.query(CheckoutApproval).filter(
                CheckoutApproval.confirmation_id == confirmation.id,
            ).all()
            for approval in approvals:
                approval.consumed_at = now
        db.commit()
        return {
            "order_id": str(order.id),
            "status": order.status,
            "total": order.total,
            "created_at": order.created_at.isoformat(),
        }
    except CheckoutError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
