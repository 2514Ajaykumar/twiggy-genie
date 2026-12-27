from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.preferences import (
    CITY_CENTERS,
    SUPPORTED_CITIES,
    SUPPORTED_DIETS,
    normalize_allergens,
)
from app.core.security import (
    create_access_token,
    hash_password,
    normalize_email,
    verify_password,
)
from app.db.session import get_db
from app.models.user import User, UserProfile
from app.schemas.auth import AuthUserResponse, LoginRequest, SignupRequest, TokenResponse
from app.schemas.eval import EvalTokenRequest


router = APIRouter()


def public_user(user: User) -> AuthUserResponse:
    return AuthUserResponse(
        id=str(user.id),
        full_name=user.full_name,
        email=user.email,
        is_evaluation_user=user.is_evaluation_user,
    )


@router.post("/signup", response_model=TokenResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    email = normalize_email(str(payload.email))
    if db.query(User.id).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists")

    profile_city = "Bengaluru"
    latitude, longitude = CITY_CENTERS[profile_city]
    user = User(
        full_name=payload.full_name,
        email=email,
        password_hash=hash_password(payload.password),
        is_evaluation_user=False,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserProfile(
        user_id=user.id,
        city=profile_city,
        delivery_address="Delivery address not set",
        latitude=latitude,
        longitude=longitude,
        diet="veg",
        allergens=[],
        default_budget=500,
        approximate_location=True,
        profile_version=1,
    ))
    db.commit()
    db.refresh(user)
    return TokenResponse(token=create_access_token(user.id))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    email = normalize_email(str(payload.email))
    user = db.query(User).filter(User.email == email).first()
    if user is None or not user.is_active or not verify_password(user.password_hash, payload.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return TokenResponse(token=create_access_token(user.id))


@router.get("/me", response_model=AuthUserResponse)
def auth_me(current_user: User = Depends(get_current_user)):
    return public_user(current_user)


eval_router = APIRouter()


@eval_router.post("/token", response_model=TokenResponse)
def evaluation_token(payload: EvalTokenRequest, db: Session = Depends(get_db)):
    if payload.diet not in SUPPORTED_DIETS:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported diet")
    if payload.city not in SUPPORTED_CITIES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported city")
    try:
        allergens = normalize_allergens(payload.allergens)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))

    latitude, longitude = CITY_CENTERS[payload.city]
    user = User(
        full_name="Evaluation User",
        email=f"eval-{__import__('uuid').uuid4().hex}@evaluation.twiggy.local",
        password_hash=hash_password(__import__('secrets').token_urlsafe(32)),
        is_evaluation_user=True,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserProfile(
        user_id=user.id,
        city=payload.city,
        delivery_address=f"Approximate city center, {payload.city}",
        latitude=latitude,
        longitude=longitude,
        diet=payload.diet,
        allergens=allergens,
        default_budget=payload.budget,
        approximate_location=True,
        profile_version=1,
    ))
    db.commit()
    db.refresh(user)
    return TokenResponse(token=create_access_token(user.id))
