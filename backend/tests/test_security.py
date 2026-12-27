import time
from uuid import uuid4

import jwt
import pytest
from pydantic import ValidationError

from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.schemas.profile import ProfileUpdateRequest


def test_password_hash_is_not_plaintext():
    password = "A-Strong-Password-123"
    password_hash = hash_password(password)
    assert password_hash != password
    assert verify_password(password_hash, password)


def test_wrong_password_rejected():
    password_hash = hash_password("A-Strong-Password-123")
    assert not verify_password(password_hash, "wrong-password")


def test_signed_token_round_trip():
    user_id = uuid4()
    token = create_access_token(user_id)
    payload = decode_access_token(token)
    assert payload["sub"] == str(user_id)


def test_invalid_token_rejected():
    with pytest.raises(jwt.PyJWTError):
        decode_access_token("not-a-valid-token")


def test_expired_token_rejected():
    from app.core.security import signing_secret
    from app.core.config import get_settings

    settings = get_settings()
    payload = {
        "sub": str(uuid4()),
        "iat": 1,
        "exp": 1,
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(payload, signing_secret(), algorithm=settings.jwt_algorithm)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_supported_diet_values(diet):
    assert ProfileUpdateRequest(diet=diet).diet == diet


def test_invalid_diet_rejected():
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(diet="vegan")


def test_invalid_allergen_rejected():
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(allergens=["unofficial-allergen"])


def test_invalid_budget_rejected():
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(default_budget=0)


def test_invalid_city_rejected():
    with pytest.raises(ValidationError):
        ProfileUpdateRequest(city="Unknown City")
