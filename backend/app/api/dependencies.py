from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User


def _authenticated(authorization, db, *, claim_turn=False) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        payload = decode_access_token(token)
        user_id = payload["sub"]
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    query = db.query(User).filter(User.id == user_id, User.is_active.is_(True))
    if claim_turn:
        query = query.options(joinedload(User.profile)).with_for_update(of=User)
    user = query.first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    return user


def get_current_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User:
    return _authenticated(authorization, db)


def claim_turn_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> User:
    return _authenticated(authorization, db, claim_turn=True)
