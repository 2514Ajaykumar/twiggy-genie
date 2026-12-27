from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem
from app.models.user import User
from app.schemas.commerce import CartItemRequest, CartQuantityRequest
from app.services.eta import simulated_eta_minutes
from app.services.safety import normalize_allergens, validate_dish
from app.services.checkout import invalidate_cart_confirmations


router = APIRouter()


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.query(Cart).filter(Cart.user_id == user.id, Cart.active.is_(True)).with_for_update().first()
    if cart is None:
        cart = Cart(user_id=user.id, version=1, active=True, request_allergens=[])
        db.add(cart)
        db.flush()
    return cart


def cart_payload(db: Session, user: User, cart: Cart) -> dict:
    items = db.query(CartItem, Dish, Restaurant).join(Dish, Dish.id == CartItem.dish_id).join(
        Restaurant, Restaurant.id == Dish.restaurant_id
    ).filter(CartItem.cart_id == cart.id).order_by(Dish.name.asc(), Dish.id.asc()).all()

    total = 0
    dish_items = []
    max_prep = 0
    eta = 0
    safety_checks = []
    for cart_item, dish, restaurant in items:
        total += dish.price * cart_item.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        safety_checks.extend(validate_dish(
            dish, restaurant, user.profile.diet, user.profile.allergens, cart.request_allergens, cart_item.quantity
        ))
        dish_items.append({
            "dish_id": dish.id,
            "name": dish.name,
            "restaurant_id": dish.restaurant_id,
            "quantity": cart_item.quantity,
            "unit_price": dish.price,
            "line_total": dish.price * cart_item.quantity,
            "allergens": dish.allergens,
            "veg_type": dish.veg_type,
        })
    if items:
        _, _, restaurant = items[0]
        eta = simulated_eta_minutes(
            float(restaurant.lat), float(restaurant.lng),
            float(user.profile.latitude), float(user.profile.longitude),
            max_prep,
        )

    budget_info = []
    if cart.request_budget is not None and total > cart.request_budget:
        budget_info.append({"code": "BUDGET_EXCEEDED", "message": "Cart exceeds the explicit request budget."})
    if total > user.profile.default_budget:
        budget_info.append({"code": "DEFAULT_BUDGET_APPROVAL_REQUIRED", "message": "Cart exceeds the default profile budget."})
    if total > 2000:
        budget_info.append({"code": "HIGH_VALUE_CONFIRMATION_REQUIRED", "message": "Cart requires additional confirmation above Rs.2000."})

    unique_codes = {check.code: {"code": check.code, "message": check.message, "field": check.field} for check in safety_checks}
    for check in budget_info:
        unique_codes[check["code"]] = check
    return {
        "cart_id": str(cart.id),
        "cart_version": cart.version,
        "restaurant_id": cart.restaurant_id,
        "items": dish_items,
        "subtotal": total,
        "total": total,
        "estimated_delivery_minutes": eta,
        "simulated_eta": True,
        "safety_passport": {
            "valid": not unique_codes,
            "checks": list(unique_codes.values()),
            "declared_allergen_validation_only": True,
        },
        "request_budget": cart.request_budget,
    }


@router.get("")
def view_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = get_or_create_cart(db, current_user)
    db.commit()
    return cart_payload(db, current_user, cart)


def validate_proposed_cart(db, user, cart):
    db.flush()
    checks = cart_payload(db, user, cart)["safety_passport"]["checks"]
    blocking = [item for item in checks if item["code"] not in {
        "HIGH_VALUE_CONFIRMATION_REQUIRED", "DEFAULT_BUDGET_APPROVAL_REQUIRED"
    }]
    if blocking:
        db.rollback()
        raise HTTPException(status_code=422,detail={"validation":blocking})


@router.post("/items")
def add_item(payload: CartItemRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        dish = db.query(Dish).filter(Dish.id == payload.dish_id).first()
        restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first() if dish else None
        try:
            extra_allergens = normalize_allergens(payload.excluded_allergens)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"validation": [{"code": "ALLERGEN_CONFLICT", "message": str(exc)}]})
        checks = validate_dish(dish, restaurant, current_user.profile.diet, current_user.profile.allergens, extra_allergens, payload.quantity)
        if checks:
            raise HTTPException(status_code=422, detail={"validation": [{"code": c.code, "message": c.message} for c in checks]})
        cart = get_or_create_cart(db, current_user)
        if cart.restaurant_id and cart.restaurant_id != restaurant.id:
            raise HTTPException(status_code=409, detail={"code": "RESTAURANT_CONFLICT", "message": "This cart contains another restaurant. Approval is required before replacing it."})
        cart.request_budget = payload.explicit_budget if payload.explicit_budget is not None else cart.request_budget
        cart.request_allergens = sorted(set(normalize_allergens(cart.request_allergens + current_user.profile.allergens + extra_allergens)))
        cart.restaurant_id = restaurant.id

        existing = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id).first()
        if existing:
            existing.quantity = payload.quantity
        else:
            db.add(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=payload.quantity))
        validate_proposed_cart(db,current_user,cart)
        cart.version += 1
        invalidate_cart_confirmations(db, cart_id=cart.id)
        db.commit()
        db.refresh(cart)
        return cart_payload(db, current_user, cart)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.patch("/items/{dish_id}")
def update_item(dish_id: str, payload: CartQuantityRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id, Cart.active.is_(True)).with_for_update().first()
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart not found")
    item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    dish = db.query(Dish).filter(Dish.id == dish_id).first()
    restaurant = db.query(Restaurant).filter(Restaurant.id == dish.restaurant_id).first()
    checks = validate_dish(dish, restaurant, current_user.profile.diet, current_user.profile.allergens, cart.request_allergens, payload.quantity)
    if checks:
        raise HTTPException(status_code=422, detail={"validation": [{"code": c.code, "message": c.message} for c in checks]})
    item.quantity = payload.quantity
    validate_proposed_cart(db,current_user,cart)
    cart.version += 1
    invalidate_cart_confirmations(db, cart_id=cart.id)
    db.commit()
    db.refresh(cart)
    return cart_payload(db, current_user, cart)


@router.delete("/items/{dish_id}")
def remove_item(dish_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id, Cart.active.is_(True)).with_for_update().first()
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart not found")
    item = db.query(CartItem).filter(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id).first()
    if item is None:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(item)
    db.flush()
    cart.version += 1
    if db.query(CartItem).filter(CartItem.cart_id == cart.id).count() == 0:
        cart.restaurant_id = None
    invalidate_cart_confirmations(db, cart_id=cart.id)
    db.commit()
    db.refresh(cart)
    return cart_payload(db, current_user, cart)


@router.delete("")
def clear_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cart = db.query(Cart).filter(Cart.user_id == current_user.id, Cart.active.is_(True)).with_for_update().first()
    if cart is None:
        raise HTTPException(status_code=404, detail="Cart not found")
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete(synchronize_session=False)
    cart.restaurant_id = None
    cart.request_budget = None
    cart.request_allergens = []
    cart.version += 1
    invalidate_cart_confirmations(db, cart_id=cart.id)
    db.commit()
    db.refresh(cart)
    return cart_payload(db, current_user, cart)
