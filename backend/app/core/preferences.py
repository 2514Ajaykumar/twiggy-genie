import json
from pathlib import Path

SUPPORTED_CITIES = ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")
SUPPORTED_DIETS = ("veg", "jain", "eggetarian", "nonveg")

CITY_CENTERS = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}

ALLERGEN_ALIASES = {
    "peanuts": "peanut",
    "nut": "tree nut",
    "nuts": "tree nut",
    "treenut": "tree nut",
    "tree-nut": "tree nut",
    "milk": "dairy",
    "wheat": "gluten",
    "crustacean": "shellfish",
}


from functools import lru_cache

@lru_cache
def official_allergens() -> set[str]:
    path = Path(__file__).resolve().parents[3] / "data" / "raw" / "dishes.json"
    with path.open("r", encoding="utf-8") as handle:
        dishes = json.load(handle)
    normalized = set()
    for dish in dishes:
        for item in (dish.get("allergens") or []):
            key = " ".join(str(item).strip().lower().replace("_", " ").replace("-", " ").split())
            key = ALLERGEN_ALIASES.get(key, key)
            normalized.add(key)
    normalized.add("tree nut")
    return normalized


def normalize_allergens(values: list[str]) -> list[str]:
    official = official_allergens()
    normalized: list[str] = []
    for value in values:
        key = str(value).strip().lower().replace("_", " ").replace("-", " ")
        key = " ".join(key.split())
        key = ALLERGEN_ALIASES.get(key, key)
        if key not in official:
            raise ValueError(f"Unsupported allergen: {value}")
        if key not in normalized:
            normalized.append(key)
    return normalized
