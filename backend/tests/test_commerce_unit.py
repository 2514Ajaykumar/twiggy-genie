from types import SimpleNamespace

from app.services.eta import haversine_km, simulated_eta_minutes
from app.services.safety import diet_conflict, validate_dish


def test_zero_distance_eta_uses_preparation_only():
    assert haversine_km(12.9716, 77.5946, 12.9716, 77.5946) == 0
    assert simulated_eta_minutes(12.9716, 77.5946, 12.9716, 77.5946, 15, 20) == 15


def test_normal_distance_eta_is_preparation_plus_ceiling_travel():
    eta = simulated_eta_minutes(12.9716, 77.5946, 13.0827, 80.2707, 20, 20)
    assert eta > 20


def test_vegetarian_and_jain_rules():
    veg = SimpleNamespace(veg_type="veg", jain_friendly=True)
    egg = SimpleNamespace(veg_type="egg", jain_friendly=False)
    nonveg = SimpleNamespace(veg_type="nonveg", jain_friendly=False)
    assert not diet_conflict("veg", veg)
    assert diet_conflict("veg", egg)
    assert not diet_conflict("jain", veg)
    assert diet_conflict("jain", egg)
    assert not diet_conflict("eggetarian", egg)
    assert diet_conflict("eggetarian", nonveg)


def test_allergen_conflict_and_closed_restaurant():
    dish = SimpleNamespace(id="D0001", restaurant_id="R001", veg_type="veg", jain_friendly=True, allergens=["peanut"])
    restaurant = SimpleNamespace(id="R001", is_open=False)
    results = validate_dish(dish, restaurant, "veg", ["peanut"], [])
    codes = {result.code for result in results}
    assert "ALLERGEN_CONFLICT" in codes
    assert "RESTAURANT_CLOSED" in codes


def test_invalid_quantity_rejected():
    dish = SimpleNamespace(id="D0001", restaurant_id="R001", veg_type="veg", jain_friendly=True, allergens=[])
    restaurant = SimpleNamespace(id="R001", is_open=True)
    results = validate_dish(dish, restaurant, "veg", [], [], 21)
    assert "INVALID_QUANTITY" in {result.code for result in results}
