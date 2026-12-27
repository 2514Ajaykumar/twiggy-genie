from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.preferences import CITY_CENTERS
from app.db.session import get_db
from app.models.user import User, UserProfile
from app.schemas.profile import ProfileResponse, ProfileUpdateRequest
from app.services.checkout import invalidate_cart_confirmations


router = APIRouter()


def profile_response(profile: UserProfile) -> ProfileResponse:
    return ProfileResponse(
        city=profile.city,
        delivery_address=profile.delivery_address,
        latitude=float(profile.latitude),
        longitude=float(profile.longitude),
        diet=profile.diet,
        allergens=list(profile.allergens),
        default_budget=profile.default_budget,
        approximate_location=profile.approximate_location,
        profile_version=profile.profile_version,
    )


@router.get("", response_model=ProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")
    return profile_response(profile)


@router.patch("", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = (db.query(UserProfile).filter(UserProfile.user_id == current_user.id)
               .populate_existing().with_for_update().first())
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    relevant_change = False
    for field in ("city", "delivery_address", "latitude", "longitude", "diet", "allergens", "default_budget"):
        value = getattr(payload, field)
        if value is not None:
            setattr(profile, field, value)
            relevant_change = True

    if payload.latitude is not None or payload.longitude is not None:
        profile.approximate_location = False
    elif payload.city is not None:
        latitude, longitude = CITY_CENTERS[payload.city]
        profile.latitude = latitude
        profile.longitude = longitude
        profile.approximate_location = True

    if relevant_change:
        profile.profile_version += 1
        invalidate_cart_confirmations(db, user_id=current_user.id)
    db.commit()
    db.refresh(profile)
    return profile_response(profile)
