import pytest

from app.agent.constraints import Ask, Constraints
from app.agent.hinglish import normalize
from app.services.suggestions import occasion


@pytest.mark.parametrize("hour,meal", [(6,"Breakfast"),(11,"Lunch"),(17,"Evening snack"),(19,"Dinner")])
def test_local_hour(hour, meal):
    assert occasion(hour)[0] == meal


def test_mixed_filters():
    rules = Constraints()
    rules.read(normalize("300 rupaye ke andar kuch spicy veg suggest karo.", []))
    rules.read(normalize("Peanuts nahi chahiye.", []))
    assert (rules.budget, rules.min_spice_level, rules.diet, rules.excluded_allergens) == (
        300, 3, "veg", ["peanut"]
    )
    assert normalize("Isko do kar do.", [{"dish_id":"D1"}]) == "set quantity to 2 for D1"
    with pytest.raises(Ask):
        normalize("Isko do kar do.", [{"dish_id":"D1"}, {"dish_id":"D2"}])


def test_hindi_review_only():
    assert normalize("Haan, order kar do.", []) == "review order"
    with pytest.raises(Ask):
        normalize("हाँ", [])


def test_hinglish_negations_and_profile_priority():
    rules = Constraints()
    rules.read(normalize("Non-veg nahi chahiye, moongphali nahi chahiye", []))
    assert rules.diet == "veg" and rules.excluded_allergens == ["peanut"]
    effective = rules.effective(dict(city="Pune", diet="jain", allergens=["dairy"]))
    assert effective.diet == "jain" and effective.excluded_allergens == ["dairy", "peanut"]
