import json
import sys
from pathlib import Path
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.dialects.postgresql import insert

from app.db.session import SessionLocal
from app.models.catalog import Dish, Restaurant


ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"


def seed() -> tuple[int, int]:
    with (RAW / "restaurants.json").open("r", encoding="utf-8") as handle:
        restaurants = json.load(handle)
    with (RAW / "dishes.json").open("r", encoding="utf-8") as handle:
        dishes = json.load(handle)

    if len(restaurants) != 120 or len(dishes) != 3000:
        raise RuntimeError("Official dataset counts changed unexpectedly")

    restaurant_ids = {row["id"] for row in restaurants}
    if any(row["restaurant_id"] not in restaurant_ids for row in dishes):
        raise RuntimeError("Dish restaurant foreign keys are invalid")

    restaurant_values = [
        {
            "id": row["id"],
            "name": row["name"],
            "city": row["city"],
            "cuisine": row["cuisine"],
            "description": row["description"],
            "lat": row["lat"],
            "lng": row["lng"],
            "rating": row["rating"],
            "open_hours": row["open_hours"],
            "is_open": row["is_open"],
            "price_band": row["price_band"],
        }
        for row in restaurants
    ]
    dish_values = [
        {
            "id": row["id"],
            "restaurant_id": row["restaurant_id"],
            "name": row["name"],
            "veg_type": row["veg_type"],
            "jain_friendly": row["jain_friendly"],
            "spice_level": row["spice_level"],
            "allergens": row["allergens"],
            "price": row["price"],
            "prep_minutes": row["prep_minutes"],
            "rating": row["rating"],
        }
        for row in dishes
    ]

    with SessionLocal() as session, session.begin():
        session.execute(text("SET LOCAL statement_timeout = '90s'"))
        session.execute(text("SET LOCAL lock_timeout = '10s'"))

        restaurant_statement = insert(Restaurant).values(restaurant_values).on_conflict_do_update(
            index_elements=["id"],
            set_={
                "name": insert(Restaurant).excluded.name,
                "city": insert(Restaurant).excluded.city,
                "cuisine": insert(Restaurant).excluded.cuisine,
                "description": insert(Restaurant).excluded.description,
                "lat": insert(Restaurant).excluded.lat,
                "lng": insert(Restaurant).excluded.lng,
                "rating": insert(Restaurant).excluded.rating,
                "open_hours": insert(Restaurant).excluded.open_hours,
                "is_open": insert(Restaurant).excluded.is_open,
                "price_band": insert(Restaurant).excluded.price_band,
            },
        )
        session.execute(restaurant_statement)

        dish_statement = insert(Dish).values(dish_values).on_conflict_do_update(
            index_elements=["id"],
            set_={
                "restaurant_id": insert(Dish).excluded.restaurant_id,
                "name": insert(Dish).excluded.name,
                "veg_type": insert(Dish).excluded.veg_type,
                "jain_friendly": insert(Dish).excluded.jain_friendly,
                "spice_level": insert(Dish).excluded.spice_level,
                "allergens": insert(Dish).excluded.allergens,
                "price": insert(Dish).excluded.price,
                "prep_minutes": insert(Dish).excluded.prep_minutes,
                "rating": insert(Dish).excluded.rating,
            },
        )
        session.execute(dish_statement)
        return session.query(Restaurant).count(), session.query(Dish).count()


if __name__ == "__main__":
    counts = seed()
    print(f"Seed complete: {counts[0]} restaurants, {counts[1]} dishes")
