from pydantic import BaseModel, Field, field_validator

from app.core.preferences import (
    SUPPORTED_CITIES,
    SUPPORTED_DIETS,
    normalize_allergens,
)


class ProfileResponse(BaseModel):
    city: str
    delivery_address: str
    latitude: float
    longitude: float
    diet: str
    allergens: list[str]
    default_budget: int
    approximate_location: bool
    profile_version: int


class ProfileUpdateRequest(BaseModel):
    city: str | None = None
    delivery_address: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    default_budget: int | None = Field(default=None, ge=1, le=100000)

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str | None) -> str | None:
        if value is not None and value not in SUPPORTED_CITIES:
            raise ValueError("Unsupported city")
        return value

    @field_validator("diet")
    @classmethod
    def validate_diet(cls, value: str | None) -> str | None:
        if value is not None and value not in SUPPORTED_DIETS:
            raise ValueError("Unsupported diet")
        return value

    @field_validator("delivery_address")
    @classmethod
    def validate_address(cls, value: str | None) -> str | None:
        if value is not None:
            value = " ".join(value.strip().split())
            if not 3 <= len(value) <= 500:
                raise ValueError("Delivery address must be between 3 and 500 characters")
        return value

    @field_validator("latitude")
    @classmethod
    def validate_latitude(cls, value: float | None) -> float | None:
        if value is not None and not -90 <= value <= 90:
            raise ValueError("Latitude must be between -90 and 90")
        return value

    @field_validator("longitude")
    @classmethod
    def validate_longitude(cls, value: float | None) -> float | None:
        if value is not None and not -180 <= value <= 180:
            raise ValueError("Longitude must be between -180 and 180")
        return value

    @field_validator("allergens")
    @classmethod
    def validate_allergens(cls, values: list[str] | None) -> list[str] | None:
        if values is not None:
            try:
                return normalize_allergens(values)
            except ValueError as exc:
                raise ValueError(str(exc)) from exc
        return values
