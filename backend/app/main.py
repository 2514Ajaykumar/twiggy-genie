from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.auth import eval_router, router as auth_router
from app.api.profile import router as profile_router
from app.api.catalog import router as catalog_router
from app.api.cart import router as cart_router
from app.api.orders import router as orders_router
from app.api.personal import router as personal_router
from app.api.checkout import router as checkout_router
from contextlib import asynccontextmanager
from app.mcp.server import mcp
from app.mcp.middleware import McpBearerMiddleware
from app.core.config import get_settings
from app.core.limits import PublicLimits
from app.db.session import engine


settings = get_settings()
mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        async with mcp_app.router.lifespan_context(mcp_app):
            yield
    finally:
        engine.dispose()


app = FastAPI(
    title="Twiggy Genie API",
    description="Backend foundation for the Twiggy Genie commerce and AI platform.",
    version="0.0.1",
    lifespan=lifespan,
)

app.add_middleware(McpBearerMiddleware)
if settings.app_env == 'production':
    app.add_middleware(PublicLimits, origins=settings.cors_origins)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth_router, prefix="/api/auth", tags=["authentication"])
app.include_router(profile_router, prefix="/api/profile", tags=["profile"])
app.include_router(eval_router, prefix="/api/eval", tags=["evaluation"])
app.include_router(catalog_router, prefix="/api", tags=["catalog"])
app.include_router(cart_router, prefix="/api/cart", tags=["cart"])
app.include_router(orders_router, prefix="/api", tags=["orders"])
app.include_router(personal_router, prefix="/api", tags=["personal"])
app.include_router(checkout_router, prefix="/api", tags=["checkout"])
@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/ready")
def ready(response: Response) -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "ready"}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}


from app.api.chat import router as chat_router
app.include_router(chat_router)
app.mount("/", mcp_app)
