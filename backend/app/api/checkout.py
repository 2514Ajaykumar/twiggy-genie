from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.checkout import ApproveCheckoutRequest, PlaceOrderRequest
from app.services.checkout import CheckoutError, approve_checkout, place_order, preview_order


router = APIRouter()


def checkout_http_error(exc: CheckoutError) -> HTTPException:
    detail = {"code": exc.code, "message": exc.message, **exc.extra}
    return HTTPException(status_code=exc.status_code, detail=detail)


@router.post("/cart/preview")
def preview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return preview_order(db, current_user)
    except CheckoutError as exc:
        raise checkout_http_error(exc)


@router.post("/orders/place")
def place(payload: PlaceOrderRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return place_order(db, current_user, payload.confirmation_id, payload.approval_challenge_id)
    except CheckoutError as exc:
        raise checkout_http_error(exc)


@router.post("/orders/approve")
def approve(payload: ApproveCheckoutRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return approve_checkout(db, current_user, payload.confirmation_id, payload.approval_challenge_id)
    except CheckoutError as exc:
        raise checkout_http_error(exc)
