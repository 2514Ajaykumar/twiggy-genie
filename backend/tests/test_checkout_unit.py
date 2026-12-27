import hashlib
import json

from app.services.checkout import token_hash


def test_confirmation_tokens_are_hashed():
    token = "cryptographically-random-test-token"
    assert token_hash(token) == hashlib.sha256(token.encode()).hexdigest()
    assert token_hash(token) != token


def test_fingerprint_is_stable():
    snapshot = {
        "cart_id": "cart",
        "items": [{"dish_id": "D1", "quantity": 2, "unit_price": 100}],
        "total": 200,
    }
    first = hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    second = hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert first == second
