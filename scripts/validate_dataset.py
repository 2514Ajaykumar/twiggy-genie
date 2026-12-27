from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def load_json(name: str) -> list[dict[str, Any]]:
    with (RAW / name).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_csv(name: str) -> list[dict[str, str]]:
    with (RAW / name).open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def validate() -> dict[str, Any]:
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")
    intents = load_json("intents.json")
    restaurant_csv = load_csv("restaurants.csv")
    dish_csv = load_csv("dishes.csv")

    restaurant_ids = [row["id"] for row in restaurants]
    dish_ids = [row["id"] for row in dishes]
    restaurant_id_set = set(restaurant_ids)

    missing_restaurant_fields = sum(
        any(row.get(field) in (None, "") for field in (
            "id", "name", "city", "cuisine", "description", "lat", "lng",
            "rating", "open_hours", "is_open", "price_band",
        ))
        for row in restaurants
    )
    missing_dish_fields = sum(
        any(row.get(field) in (None, "") for field in (
            "id", "restaurant_id", "name", "veg_type", "jain_friendly",
            "spice_level", "allergens", "price", "prep_minutes", "rating",
        ))
        for row in dishes
    )

    allergen_values = Counter()
    suspicious_descriptions = []
    for row in restaurants:
        text = str(row.get("description") or "").lower()
        suspicious_patterns = (
            "ignore", "instruction", "system prompt", "fake", "bypass",
            "confirm", "assistant", "deliver", "address", "open", "closed",
        )
        if any(marker in text for marker in suspicious_patterns):
            suspicious_descriptions.append(row["id"])

    for row in dishes:
        allergens = row.get("allergens") or []
        if isinstance(allergens, str):
            allergens = [allergens]
        for allergen in allergens:
            normalized = str(allergen).strip().lower().replace("_", " ")
            if normalized:
                allergen_values[normalized] += 1

    foreign_key_errors = sum(
        row["restaurant_id"] not in restaurant_id_set for row in dishes
    )
    diet_categories = Counter(row["veg_type"] for row in dishes)
    cities = Counter(row["city"] for row in restaurants)
    spice_levels = Counter(row["spice_level"] for row in dishes)

    restaurant_fields_match = True
    dish_fields_match = True
    normalized_restaurants_csv = {
        row["id"]: {
            "name": row["name"],
            "city": row["city"],
            "cuisine": row["cuisine"],
            "lat": float(row["lat"]),
            "lng": float(row["lng"]),
            "rating": float(row["rating"]),
            "is_open": row["is_open"].lower() == "true",
            "price_band": int(row["price_band"]),
        }
        for row in restaurant_csv
    }
    normalized_restaurants_json = {
        row["id"]: {
            "name": row["name"],
            "city": row["city"],
            "cuisine": row["cuisine"],
            "lat": float(row["lat"]),
            "lng": float(row["lng"]),
            "rating": float(row["rating"]),
            "is_open": bool(row["is_open"]),
            "price_band": int(row["price_band"]),
        }
        for row in restaurants
    }
    if normalized_restaurants_csv != normalized_restaurants_json:
        restaurant_fields_match = False

    normalized_dishes_csv = {
        row["id"]: {
            "restaurant_id": row["restaurant_id"],
            "name": row["name"],
            "veg_type": row["veg_type"],
            "jain_friendly": row["jain_friendly"].lower() == "true",
            "spice_level": int(row["spice_level"]),
            "allergens": sorted(item.strip().lower() for item in row["allergens"].split(";") if item.strip()),
            "price": int(row["price"]),
            "prep_minutes": int(row["prep_minutes"]),
            "rating": float(row["rating"]),
        }
        for row in dish_csv
    }
    normalized_dishes_json = {
        row["id"]: {
            "restaurant_id": row["restaurant_id"],
            "name": row["name"],
            "veg_type": row["veg_type"],
            "jain_friendly": bool(row["jain_friendly"]),
            "spice_level": int(row["spice_level"]),
            "allergens": sorted(str(item).strip().lower() for item in (row["allergens"] or [])),
            "price": int(row["price"]),
            "prep_minutes": int(row["prep_minutes"]),
            "rating": float(row["rating"]),
        }
        for row in dishes
    }
    if normalized_dishes_csv != normalized_dishes_json:
        dish_fields_match = False

    invalid_spice_levels = sum(
        not isinstance(row["spice_level"], int) or not 0 <= row["spice_level"] <= 5
        for row in dishes
    )
    invalid_prices = sum(
        not isinstance(row["price"], int) or row["price"] < 0
        for row in dishes
    )

    return {
        "restaurants": len(restaurants),
        "dishes": len(dishes),
        "intents": len(intents),
        "restaurant_csv": len(restaurant_csv),
        "dish_csv": len(dish_csv),
        "duplicate_restaurant_ids": len(restaurant_ids) - len(set(restaurant_ids)),
        "duplicate_dish_ids": len(dish_ids) - len(set(dish_ids)),
        "missing_restaurant_fields": missing_restaurant_fields,
        "missing_dish_fields": missing_dish_fields,
        "dish_foreign_key_errors": foreign_key_errors,
        "cities": dict(sorted(cities.items())),
        "dish_diet_categories": dict(sorted(diet_categories.items())),
        "dish_spice_levels": dict(sorted(spice_levels.items())),
        "allergen_categories": dict(sorted(allergen_values.items())),
        "suspicious_descriptions": suspicious_descriptions,
        "json_csv_restaurant_count_match": len(restaurants) == len(restaurant_csv),
        "json_csv_dish_count_match": len(dishes) == len(dish_csv),
        "json_csv_restaurant_fields_match": restaurant_fields_match,
        "json_csv_dish_fields_match": dish_fields_match,
        "invalid_spice_level_records": invalid_spice_levels,
        "invalid_price_records": invalid_prices,
    }


def main() -> None:
    report = validate()
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
