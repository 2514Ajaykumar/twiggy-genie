from datetime import datetime, timezone, timedelta

from sqlalchemy.orm import Session

from app.models.commerce import Cart, CartItem, Order, OrderItem, OrderStatusEvent
from app.models.catalog import Dish, Restaurant
from app.models.user import User


ACCELERATED_TIMELINE = {
    "ACCEPTED": 10,
    "PREPARING": 20,
    "OUT_FOR_DELIVERY": 45,
    "DELIVERED": 90,
}
CANCEL_CUTOFF_SECONDS = 10


def create_order_internal(db: Session, user: User, cart: Cart) -> Order:
    cart = db.query(Cart).filter(Cart.id == cart.id).with_for_update().first()
    items = db.query(CartItem).filter(CartItem.cart_id == cart.id).all()
    if not items:
        raise ValueError("Cart is empty")
    restaurant_ids = {db.query(Dish.restaurant_id).filter(Dish.id == item.dish_id).scalar() for item in items}
    if len(restaurant_ids) != 1:
        raise ValueError("Cart must contain dishes from one restaurant")
    restaurant_id = next(iter(restaurant_ids))
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id).with_for_update().first()
    if restaurant is None or not restaurant.is_open:
        raise ValueError("Restaurant is closed or unavailable")

    total = 0
    max_prep = 0
    order = Order(
        user_id=user.id,
        restaurant_id=restaurant_id,
        status="PLACED",
        total=0,
        delivery_address=user.profile.delivery_address,
        city=user.profile.city,
        latitude=user.profile.latitude,
        longitude=user.profile.longitude,
        estimated_delivery_minutes=0,
    )
    db.add(order)
    db.flush()
    for cart_item in items:
        dish = db.query(Dish).filter(Dish.id == cart_item.dish_id).with_for_update().first()
        total += dish.price * cart_item.quantity
        max_prep = max(max_prep, dish.prep_minutes)
        db.add(OrderItem(
            order_id=order.id,
            original_dish_id=dish.id,
            dish_name=dish.name,
            unit_price=dish.price,
            quantity=cart_item.quantity,
            veg_type=dish.veg_type,
            jain_friendly=dish.jain_friendly,
            allergens=dish.allergens,
        ))
    order.total = total
    from app.services.eta import simulated_eta_minutes
    order.estimated_delivery_minutes = simulated_eta_minutes(
        float(restaurant.lat), float(restaurant.lng),
        float(user.profile.latitude), float(user.profile.longitude),
        max_prep,
    )
    db.add(OrderStatusEvent(order_id=order.id, previous_status=None, new_status="PLACED"))
    db.query(CartItem).filter(CartItem.cart_id == cart.id).delete(synchronize_session=False)
    cart.active = False
    cart.restaurant_id = None
    return order


def reconcile_order(db: Session, order: Order) -> Order:
    order = db.query(Order).filter(Order.id == order.id).populate_existing().with_for_update().first()
    if order.status in ("DELIVERED", "CANCELLED"):
        return order
    elapsed = (datetime.now(timezone.utc) - order.created_at).total_seconds()
    next_status = order.status
    if elapsed >= ACCELERATED_TIMELINE["DELIVERED"]:
        next_status = "DELIVERED"
    elif elapsed >= ACCELERATED_TIMELINE["OUT_FOR_DELIVERY"]:
        next_status = "OUT_FOR_DELIVERY"
    elif elapsed >= ACCELERATED_TIMELINE["PREPARING"]:
        next_status = "PREPARING"
    elif elapsed >= ACCELERATED_TIMELINE["ACCEPTED"]:
        next_status = "ACCEPTED"
    if next_status != order.status:
        previous = order.status
        order.status = next_status
        if next_status == "ACCEPTED":
            order.accepted_at = datetime.now(timezone.utc)
        elif next_status == "PREPARING":
            order.preparing_at = datetime.now(timezone.utc)
        elif next_status == "OUT_FOR_DELIVERY":
            order.out_for_delivery_at = datetime.now(timezone.utc)
        elif next_status == "DELIVERED":
            order.delivered_at = datetime.now(timezone.utc)
        db.add(OrderStatusEvent(order_id=order.id, previous_status=previous, new_status=next_status))
        db.commit()
    return order
