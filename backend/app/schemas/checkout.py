from pydantic import BaseModel, Field


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=32, max_length=128)
    approval_challenge_id: str | None = Field(default=None, min_length=32, max_length=128)


class ApproveCheckoutRequest(BaseModel):
    confirmation_id: str = Field(min_length=32, max_length=128)
    approval_challenge_id: str = Field(min_length=32, max_length=128)
