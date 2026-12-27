from dataclasses import dataclass
from typing import Iterable

from app.core.preferences import ALLERGEN_ALIASES, official_allergens


@dataclass(frozen=True)
class ValidationResult:
    code: str
    message: str
    field: str | None = None


def normalize_allergens(values: Iterable[str]) -> list[str]:
    official = official_allergens()
    normalized: list[str] = []
    for value in values:
        key = " ".join(str(value).strip().lower().replace("_", " ").replace("-", " ").split())
        key = ALLERGEN_ALIASES.get(key, key)
        if key not in official:
            raise ValueError(f"Unsupported allergen: {value}")
        if key not in normalized:
            normalized.append(key)
    return normalized


def diet_conflict(diet: str, dish: object) -> bool:
    if diet == "veg":
        return dish.veg_type != "veg"
    if diet == "jain":
        return dish.veg_type != "veg" or not dish.jain_friendly
    if diet == "eggetarian":
        return dish.veg_type not in ("veg", "egg")
    if diet == "nonveg":
        return False
    raise ValueError("Unsupported diet")


def validate_dish(
    dish: object,
    restaurant: object,
    diet: str,
    profile_allergens: Iterable[str],
    request_allergens: Iterable[str] = (),
    quantity: int = 1,
) -> list[ValidationResult]:
    results: list[ValidationResult] = []
    if quantity < 1 or quantity > 20:
        results.append(ValidationResult("INVALID_QUANTITY", "Quantity must be between 1 and 20.", "quantity"))
    if dish is None:
        return [ValidationResult("DISH_NOT_FOUND", "Dish was not found.", "dish_id")]
    if restaurant is None:
        results.append(ValidationResult("DISH_NOT_FOUND", "Restaurant was not found.", "restaurant_id"))
        return results
    if not restaurant.is_open:
        results.append(ValidationResult("RESTAURANT_CLOSED", "This restaurant is closed.", "restaurant_id"))
    if dish.restaurant_id != restaurant.id:
        results.append(ValidationResult("DISH_NOT_FOUND", "Dish does not belong to this restaurant.", "dish_id"))
    if diet_conflict(diet, dish):
        results.append(ValidationResult("DIET_VIOLATION", "Dish conflicts with the user's dietary preference.", "diet"))

    combined_allergens = set(normalize_allergens(profile_allergens))
    combined_allergens.update(normalize_allergens(request_allergens))
    dish_allergens = set(normalize_allergens(dish.allergens))
    if combined_allergens & dish_allergens:
        results.append(ValidationResult("ALLERGEN_CONFLICT", "Dish has a declared allergen conflict.", "allergens"))
    return results
