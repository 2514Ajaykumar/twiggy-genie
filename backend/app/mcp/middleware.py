from starlette.middleware.base import BaseHTTPMiddleware
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.security import decode_access_token
from app.db.session import engine
from sqlalchemy.orm import Session, joinedload
from app.mcp.auth_context import current_user_id, request_user
from app.models.user import User

# One read-only statement per authenticated HTTP request.
lookup_engine = engine.execution_options(isolation_level="AUTOCOMMIT")


class McpBearerMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not request.url.path.startswith("/mcp"):
            return await call_next(request)
        authorization = request.headers.get("authorization")
        if not authorization or not authorization.lower().startswith("bearer "):
            return JSONResponse(
                {"jsonrpc": "2.0", "error": {"code": -32001, "message": "Authentication required"}},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = authorization[7:].strip()
        try:
            payload = decode_access_token(token)
            user_id = payload["sub"]
        except Exception:
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "error": {"code": -32001, "message": "Invalid or expired bearer token"},
                },
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )

        def active_user():
            with Session(lookup_engine) as db:
                user = (
                    db.query(User)
                    .options(joinedload(User.profile))
                    .filter(User.id == user_id, User.is_active.is_(True))
                    .first()
                )
                db.expunge_all()
                return user

        user = await run_in_threadpool(active_user)
        if user is None:
            return JSONResponse(
                {
                    "jsonrpc": "2.0",
                    "error": {"code": -32001, "message": "User is inactive or unavailable"},
                },
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
        token_var = current_user_id.set(user.id)
        snapshot = request_user.set(user)
        try:
            return await call_next(request)
        finally:
            request_user.reset(snapshot)
            current_user_id.reset(token_var)
