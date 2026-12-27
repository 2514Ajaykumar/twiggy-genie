import re
from typing import Literal
from pydantic import BaseModel, Field
from app.core.preferences import ALLERGEN_ALIASES, SUPPORTED_CITIES, official_allergens
from app.services.safety import normalize_allergens

DIETS = ["jain", "veg", "eggetarian", "nonveg"]


class Ask(Exception):
    pass


class Constraints(BaseModel):
    city: str | None = None
    diet: Literal["jain", "veg", "eggetarian", "nonveg"] = "nonveg"
    nonveg_only: bool | None = None
    excluded_allergens: list[str] = []
    budget: int | None = Field(None, ge=1, le=100000)
    max_price: int | None = None
    max_eta_minutes: int | None = None
    min_rating: float | None = None
    min_spice_level: int | None = None
    max_spice_level: int | None = None
    quantity: int | None = None
    cuisine: str | None = None
    restaurant: str | None = None
    dish: str | None = None
    exclusions: list[str] = []

    def effective(self, profile):
        result = self.model_copy(deep=True)
        result.diet = min(self.diet, profile["diet"], key=DIETS.index)
        result.city = self.city or profile["city"]
        result.excluded_allergens = sorted(set(self.excluded_allergens + profile["allergens"]))
        return result

    def read(self, message):
        text = message.lower().replace(",", "") if re.search(r"\d,\d{3}", message) else message.lower()
        if re.search(r"\b(vegan|halal|kosher)\b", text):
            raise Ask(
                "The catalogue cannot verify that requirement. Which declared dietary filter should I use?"
            )
        if re.search(r"\b(?:no|without|avoid)\s+(?:meat|non[- ]?veg)\b", text):
            self.diet = min(self.diet, "veg", key=DIETS.index)
        for city in SUPPORTED_CITIES:
            if city.lower() in text:
                self.city = city
        for diet, pattern in zip(
            DIETS,
            [r"\bjain", r"(?<!non )(?<!non-)\bveg(?:etarian)?\b", r"\beggetarian", r"\bnon[- ]?veg"],
        ):
            if re.search(pattern, text):
                self.diet = min(diet, self.diet, key=DIETS.index)
        # A profile permitting meat does not require meat. Only a dish request does.
        if self.diet != "nonveg":
            self.nonveg_only = None
        elif re.search(r"\bnon[- ]?veg(?:etarian)?\b", text) and not re.search(
            r"\b(?:i am|i'm|my profile is|i eat) (?:a )?non[- ]?veg", text
        ):
            self.nonveg_only = True
        names = official_allergens() | set(ALLERGEN_ALIASES)
        found = {x for x in names if re.search(r"\b" + re.escape(x) + r"s?\b", text)}
        if re.search(r"\b(no|avoid|without|exclude|except|allerg\w*)\b|[- ]free", text):
            if re.search(r"\bnuts?\b", text):
                found.add("peanut")
            for item in re.findall(r"\b(?:allergic to|allergy to|intolerant to) ([a-z-]+)", text):
                if item not in names and item.rstrip("s") not in names and item != "tree":
                    raise Ask("Which declared allergen should I exclude?")
            if not found and "allerg" in text and "my allergies" not in text:
                raise Ask("Which declared allergen should I exclude?")
            self.excluded_allergens = sorted(set(self.excluded_allergens + normalize_allergens(found)))
            for word in re.findall(r"\b(?:without|avoid|exclude|no) ([a-z]+)", text):
                if word not in names and word not in ("more", "than", "thanks", "need", "ordering", "placing", "checkout"):
                    self.exclusions = sorted(set(self.exclusions + [word]))
        amounts = re.findall(
            r"(?:under|below|within|up to|at most|budget(?: of| is| to)?|max(?:imum)?|less than)\s*(?:rs\.?|inr|\u20b9)?\s*(\d+)\b(?!\s*(?:min|hour|star))",
            text,
        )
        if not amounts and not re.search(r"\b(above|over|more than|at least)\b", text):
            amounts = re.findall(r"(?:rs\.?|inr|\u20b9)\s*(\d+)\b", text)
        if amounts:
            value = min(map(int, amounts))
            if not 1 <= value <= 100000:
                raise Ask("What total budget between Rs.1 and Rs.100000 should I use?")
            if re.search(r"each|per (?:item|dish)", text):
                self.max_price = value
            elif (
                self.budget
                and value > self.budget
                and not re.fullmatch(
                    r"(?:change|raise|set|increase) (?:my |the )?(?:total )?budget to (?:rs\.? *|\u20b9)?\d+[.!]?",
                    text.strip(),
                )
            ):
                raise Ask(
                    f"Your limit is Rs.{self.budget}. Should I keep it? To change it, say 'Set budget to {value}'."
                )
            else:
                self.budget = value
        if match := re.search(r"(\d+)\s*min", text):
            self.max_eta_minutes = min(self.max_eta_minutes or int(match[1]), int(match[1]))
        if match := re.search(r"(\d(?:\.\d+)?)\s*(?:stars?|\+ rating)", text):
            self.min_rating = float(match[1])
        if re.search(r"less spicy|not spicy|mild", text):
            self.min_spice_level, self.max_spice_level = None, 2
        elif "spicy" in text:
            self.min_spice_level, self.max_spice_level = 3, None
        if match := re.search(
            r"(?:make (?:it|that)|for|add|order|quantity to) (one|two|three|\d+)\b", text
        ):
            n = match[1]
            self.quantity = int(n) if n.isdigit() else ["", "one", "two", "three"].index(n)
        for cuisine in ("chinese", "south indian", "north indian", "italian", "thai", "mexican"):
            if cuisine in text:
                self.cuisine = cuisine
        if match := re.search(r"\bfrom ([\w ]{2,50})", text):
            self.restaurant = match[1]
        for dish in ("biryani", "paneer", "fried rice", "curry", "dosa", "pizza", "dessert"):
            if dish in text:
                self.dish = dish
                break

    def allows(self, item, *, selection=True):
        diet = item["diet_type"]
        return (
            DIETS.index(self.diet) >= {"veg": 0, "egg": 2, "nonveg": 3}[diet]
            and (not selection or not self.nonveg_only or diet == "nonveg")
            and (self.diet != "jain" or item["jain_friendly"])
            and not set(normalize_allergens(item["declared_allergens"])).intersection(
                self.excluded_allergens
            )
            and (self.max_price is None or item["price"] <= self.max_price)
            and (
                self.max_eta_minutes is None
                or item["estimated_delivery_minutes"] <= self.max_eta_minutes
            )
            and (self.min_rating is None or item["rating"] >= self.min_rating)
            and (self.min_spice_level is None or item["spice_level"] >= self.min_spice_level)
            and (self.max_spice_level is None or item["spice_level"] <= self.max_spice_level)
            and not any(word in item["name"].lower() for word in self.exclusions)
        )

    def violation(self, cart):
        if self.budget is not None and cart["total"] > self.budget:
            return "BUDGET_EXCEEDED"
        if cart["items"] and (
            self.city
            and cart["restaurant"]["city"] != self.city
            or any(not self.allows(item, selection=False) for item in cart["items"])
        ):
            return "CONSTRAINT_CONFLICT"
