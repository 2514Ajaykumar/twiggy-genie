from pydantic import BaseModel, Field


class CartItemRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=20)
    explicit_budget: int | None = Field(default=None, ge=1, le=100000)
    excluded_allergens: list[str] = Field(default_factory=list)


class CartQuantityRequest(BaseModel):
    quantity: int = Field(ge=1, le=20)


class RestaurantResult(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    lat: float
    lng: float
    rating: float
    is_open: bool
    price_band: int


class DishResult(BaseModel):
    id: str
    restaurant_id: str
    restaurant_name: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: int
    prep_minutes: int
    rating: float
    estimated_delivery_minutes: int
