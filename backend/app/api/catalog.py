from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.catalog import Dish, Restaurant
from app.models.user import User
from app.services.eta import simulated_eta_minutes
from app.services.safety import normalize_allergens


router = APIRouter()


@router.get("/restaurants")
def restaurants(
    name: str | None = None,
    cuisine: str | None = None,
    available: bool | None = None,
    min_rating: float | None = Query(default=None, ge=0, le=5),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = current_user.profile
    query = db.query(Restaurant).filter(Restaurant.city == profile.city)
    if name:
        query = query.filter(Restaurant.name.ilike(f"%{name}%"))
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if available is not None:
        query = query.filter(Restaurant.is_open.is_(available))
    if min_rating is not None:
        query = query.filter(Restaurant.rating >= min_rating)
    rows = query.order_by(Restaurant.name.asc(), Restaurant.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    return {"items": [
        {
            "id": row.id,
            "name": row.name,
            "city": row.city,
            "cuisine": row.cuisine,
            "lat": float(row.lat),
            "lng": float(row.lng),
            "rating": float(row.rating),
            "is_open": row.is_open,
            "price_band": row.price_band,
        } for row in rows
    ], "page": page, "page_size": page_size}


@router.get("/restaurants/{restaurant_id}")
def restaurant_detail(
    restaurant_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Restaurant).filter(Restaurant.id == restaurant_id, Restaurant.city == current_user.profile.city).first()
    if row is None:
        return {"item": None}
    return {"item": {
        "id": row.id, "name": row.name, "city": row.city, "cuisine": row.cuisine,
        "lat": float(row.lat), "lng": float(row.lng), "rating": float(row.rating),
        "is_open": row.is_open, "price_band": row.price_band,
    }}


@router.get("/restaurants/{restaurant_id}/menu")
def menu(
    restaurant_id: str,
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    restaurant = db.query(Restaurant).filter(Restaurant.id == restaurant_id, Restaurant.city == current_user.profile.city).first()
    if restaurant is None:
        return {"items": [], "constraints": {"error": "RESTAURANT_NOT_FOUND"}}
    query = db.query(Dish).filter(Dish.restaurant_id == restaurant_id)
    if min_price is not None:
        query = query.filter(Dish.price >= min_price)
    if max_price is not None:
        query = query.filter(Dish.price <= max_price)
    if min_spice is not None:
        query = query.filter(Dish.spice_level >= min_spice)
    if max_spice is not None:
        query = query.filter(Dish.spice_level <= max_spice)

    profile = current_user.profile
    rows = query.order_by(Dish.name.asc(), Dish.id.asc()).all()
    items = []
    for dish in rows:
        allowed = True
        if profile.diet == "veg" and dish.veg_type != "veg":
            allowed = False
        if profile.diet == "jain" and (dish.veg_type != "veg" or not dish.jain_friendly):
            allowed = False
        if profile.diet == "eggetarian" and dish.veg_type not in ("veg", "egg"):
            allowed = False
        if set(normalize_allergens(profile.allergens)) & set(normalize_allergens(dish.allergens)):
            allowed = False
        if allowed:
            eta = simulated_eta_minutes(float(restaurant.lat), float(restaurant.lng), float(profile.latitude), float(profile.longitude), dish.prep_minutes)
            items.append({
                "id": dish.id, "restaurant_id": dish.restaurant_id, "restaurant_name": restaurant.name,
                "name": dish.name, "veg_type": dish.veg_type, "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level, "allergens": list(dish.allergens), "price": dish.price,
                "prep_minutes": dish.prep_minutes, "rating": float(dish.rating),
                "estimated_delivery_minutes": eta,
            })
    return {"items": items, "constraints": {"diet": profile.diet, "allergens": profile.allergens}}


@router.get("/dishes/search")
def dish_search(
    name: str | None = None,
    cuisine: str | None = None,
    min_price: int | None = Query(default=None, ge=0),
    max_price: int | None = Query(default=None, ge=0),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    available: bool | None = None,
    excluded_allergens: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = current_user.profile
    query = db.query(Dish, Restaurant).join(Restaurant, Restaurant.id == Dish.restaurant_id).filter(Restaurant.city == profile.city)
    if name:
        query = query.filter(Dish.name.ilike(f"%{name}%"))
    if cuisine:
        query = query.filter(Restaurant.cuisine.ilike(f"%{cuisine}%"))
    if min_price is not None:
        query = query.filter(Dish.price >= min_price)
    if max_price is not None:
        query = query.filter(Dish.price <= max_price)
    if min_rating is not None:
        query = query.filter(Dish.rating >= min_rating)
    if min_spice is not None:
        query = query.filter(Dish.spice_level >= min_spice)
    if max_spice is not None:
        query = query.filter(Dish.spice_level <= max_spice)
    if available is not None:
        query = query.filter(Restaurant.is_open.is_(available))

    request_allergens = []
    if excluded_allergens:
        request_allergens = normalize_allergens([item.strip() for item in excluded_allergens.split(",") if item.strip()])
    combined_allergens = set(normalize_allergens(profile.allergens)) | set(request_allergens)

    rows = query.order_by(Restaurant.name.asc(), Dish.name.asc(), Dish.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    items = []
    for dish, restaurant in rows:
        allowed = True
        if profile.diet == "veg" and dish.veg_type != "veg":
            allowed = False
        if profile.diet == "jain" and (dish.veg_type != "veg" or not dish.jain_friendly):
            allowed = False
        if profile.diet == "eggetarian" and dish.veg_type not in ("veg", "egg"):
            allowed = False
        if combined_allergens & set(normalize_allergens(dish.allergens)):
            allowed = False
        if allowed:
            eta = simulated_eta_minutes(float(restaurant.lat), float(restaurant.lng), float(profile.latitude), float(profile.longitude), dish.prep_minutes)
            items.append({
                "id": dish.id, "restaurant_id": dish.restaurant_id, "restaurant_name": restaurant.name,
                "name": dish.name, "veg_type": dish.veg_type, "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level, "allergens": list(dish.allergens), "price": dish.price,
                "prep_minutes": dish.prep_minutes, "rating": float(dish.rating),
                "estimated_delivery_minutes": eta,
            })
    return {"items": items, "constraints": {"diet": profile.diet, "allergens": sorted(combined_allergens)}, "page": page, "page_size": page_size}
