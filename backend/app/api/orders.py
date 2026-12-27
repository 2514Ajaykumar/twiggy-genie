from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models.commerce import Order, OrderStatusEvent
from app.models.user import User
from app.services.orders import CANCEL_CUTOFF_SECONDS, reconcile_order


router = APIRouter()


def order_payload(order: Order) -> dict:
    return {
        "id": str(order.id),
        "restaurant_id": order.restaurant_id,
        "status": order.status,
        "total": order.total,
        "delivery_address": order.delivery_address,
        "city": order.city,
        "estimated_delivery_minutes": order.estimated_delivery_minutes,
        "created_at": order.created_at.isoformat(),
        "cancelled_at": order.cancelled_at.isoformat() if order.cancelled_at else None,
    }


@router.get("/orders")
def list_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = db.query(Order).filter(Order.user_id == current_user.id).order_by(Order.created_at.desc()).all()
    return {"items": [order_payload(reconcile_order(db, order)) for order in orders]}


@router.get("/orders/{order_id}")
def get_order(order_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == current_user.id).first()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"item": order_payload(reconcile_order(db, order))}


@router.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id, Order.user_id == current_user.id).with_for_update().first()
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status in ("DELIVERED", "CANCELLED"):
        raise HTTPException(status_code=409, detail={"code": "TERMINAL_ORDER", "message": "This order is already terminal."})
    elapsed = (datetime.now(timezone.utc) - order.created_at).total_seconds()
    if elapsed >= CANCEL_CUTOFF_SECONDS:
        raise HTTPException(status_code=409, detail={"code": "CANCELLATION_CUTOFF_PASSED", "message": "Cancellation cutoff has passed."})
    previous = order.status
    order.status = "CANCELLED"
    order.cancelled_at = datetime.now(timezone.utc)
    db.add(OrderStatusEvent(order_id=order.id, previous_status=previous, new_status="CANCELLED"))
    db.commit()
    db.refresh(order)
    return {"item": order_payload(order)}
