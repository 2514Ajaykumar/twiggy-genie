"""Rank catalogue dishes locally without sending raw order history to the model."""
from collections import Counter
from statistics import median

from app.models.catalog import Dish, Restaurant
from app.models.commerce import Order, OrderItem
from app.services.eta import simulated_eta_minutes
from app.services.orders import reconcile_order
from app.services.safety import validate_dish


def occasion(hour):
    if 5 <= hour < 11:
        return "Breakfast", ("dosa", "idli", "poha", "paratha", "upma")
    if 11 <= hour < 16:
        return "Lunch", ("rice", "bowl", "thali", "biryani")
    if 16 <= hour < 19:
        return "Evening snack", ("chaat", "roll", "sandwich", "samosa", "tikka")
    return "Dinner", ("curry", "biryani", "noodles", "pizza", "dal ")


def suggestions(db, user, hour, rules=None):
    profile = user.profile
    history = db.query(Order).filter(Order.user_id == user.id, Order.status != "CANCELLED")
    if profile.memory_since:
        history = history.filter(Order.created_at > profile.memory_since)
    orders = history.order_by(Order.created_at.desc()).limit(50).all()
    delivered = [o for o in orders if o.status == "DELIVERED" or reconcile_order(db, o).status == "DELIVERED"]
    counts, venues, cuisines, spices = Counter(), Counter(), Counter(), []
    restaurants = {}
    if delivered:
        venues.update(o.restaurant_id for o in delivered)
        items = db.query(OrderItem.original_dish_id, Dish.spice_level).outerjoin(
            Dish, Dish.id == OrderItem.original_dish_id
        ).filter(OrderItem.order_id.in_([o.id for o in delivered]))
        for key, spice in items:
            counts[key] += 1
            if spice is not None:
                spices.append(spice)
        for restaurant in db.query(Restaurant).filter(Restaurant.id.in_(list(venues))):
            restaurants[restaurant.id] = restaurant.name
            cuisines[restaurant.cuisine] += venues[restaurant.id]

    meal, keywords = occasion(hour) if hour is not None else (None, ())
    typical = median(o.total for o in delivered) if delivered else None
    heat = median(spices) if spices else None
    choices = []
    for dish, restaurant in db.query(Dish, Restaurant).join(
        Restaurant, Dish.restaurant_id == Restaurant.id
    ).filter(Restaurant.city == profile.city, Restaurant.is_open.is_(True),
             Dish.price <= (rules.budget if rules and rules.budget else profile.default_budget)):
        if validate_dish(dish, restaurant, profile.diet, profile.allergens):
            continue
        eta = simulated_eta_minutes(float(restaurant.lat), float(restaurant.lng),
                                    float(profile.latitude), float(profile.longitude), dish.prep_minutes)
        if rules:
            if not counts[dish.id] or not rules.allows(dict(
                diet_type=dish.veg_type, jain_friendly=dish.jain_friendly,
                declared_allergens=dish.allergens, price=dish.price,
                estimated_delivery_minutes=eta, rating=float(dish.rating),
                spice_level=dish.spice_level, name=dish.name,
            )):
                continue
            if any(key and key.lower() not in value.lower() for key, value in (
                (rules.dish, dish.name), (rules.restaurant, restaurant.name),
                (rules.cuisine, restaurant.cuisine)
            )):
                continue
        score = (counts[dish.id], any(k in dish.name.lower() for k in keywords),
                 venues[restaurant.id], cuisines[restaurant.cuisine],
                 -abs(dish.spice_level - (heat if heat is not None else dish.spice_level)),
                 -abs(dish.price - (typical or dish.price)), dish.rating, -eta, dish.id)
        choices.append((score, dict(id=dish.id, name=dish.name, restaurant=restaurant.name,
                                    cuisine=restaurant.cuisine, price=dish.price, eta=eta,
                                    orders=counts[dish.id], spice=dish.spice_level,
                                    declared_allergens=dish.allergens)))
    choices.sort(reverse=True)
    return dict(meal=meal, count=len(delivered), typical=typical, spice=heat,
                favorite=restaurants.get(venues.most_common(1)[0][0]) if venues else None,
                cuisine=cuisines.most_common(1)[0][0] if cuisines else None,
                items=[item for _, item in choices[:3]])
