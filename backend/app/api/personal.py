import asyncio
import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.dependencies import get_current_user
from app.db.session import get_db, SessionLocal
from app.models.commerce import Order
from app.services.orders import reconcile_order
from app.services.suggestions import suggestions

router = APIRouter()


@router.get("/suggestions")
def picks(hour: int = Query(ge=0, le=23), user=Depends(get_current_user), db: Session = Depends(get_db)):
    return suggestions(db, user, hour)


@router.delete("/suggestions/memory")
def forget(user=Depends(get_current_user), db: Session = Depends(get_db)):
    user.profile.memory_since = func.now()
    db.commit()
    return {"cleared": True}


def snapshot(owner, order_id):
    with SessionLocal() as db:
        order = db.query(Order).filter(Order.user_id == owner, Order.id == order_id).first()
        if not order:
            raise HTTPException(404, "Order not found")
        return reconcile_order(db, order).status


@router.get("/orders/{order_id}/events")
def events(order_id: UUID, user=Depends(get_current_user), db: Session = Depends(get_db)):
    owner = user.id
    db.rollback()  # release authentication connection before streaming
    first = snapshot(owner, order_id)

    async def updates():
        status = first
        for _ in range(50):
            yield "data: " + json.dumps({"status": status}) + "\n\n"
            if status in ("DELIVERED", "CANCELLED"):
                return
            await asyncio.sleep(2)
            status = await run_in_threadpool(snapshot, owner, order_id)

    return StreamingResponse(updates(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
