import asyncio

import httpx
import pytest

from app.core.config import Settings
from app.core.limits import PublicLimits


def test_shared_admission_and_size():
    async def scenario():
        async def ok(scope, receive, send):
            from starlette.responses import Response
            assert (await receive())["body"] == b"ok"
            await Response("ok")(scope, receive, send)

        app = PublicLimits(ok, ["https://demo.invalid"])
        app.limits = dict(app.limits, auth=(2, 1), chat=(1, 1))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="https://api.invalid") as client:
            async def post(path, **opts):
                return await client.post(path, content=b"ok", **opts)

            assert (await post("/api/eval/token")).status_code == 200
            assert (await post("/api/auth/signup")).status_code == 200
            assert (await post("/api/auth/login")).status_code == 429
            assert (await post("/mcp", headers={"Origin": "https://foreign.invalid"})).status_code == 403
            assert (await post("/mcp", headers={"Origin": "https://demo.invalid"})).status_code == 200

            async def chunks():
                yield bytes(32768)
                yield bytes(32769)

            assert (await client.post("/mcp", content=chunks())).status_code == 413
            assert (await client.post("/mcp", content=bytes(65537))).status_code == 413
            app.active["chat"] = 1
            assert (await post("/api/chat/conversations/a/messages")).status_code == 429
            app.active["chat"] = 0
            assert (await post("/api/chat/conversations/a/messages")).status_code == 200
            assert (await post("/api/chat/conversations/b/messages")).status_code == 429
            assert app.active["mcp"] == 0
            app.active["tracking"] = app.limits["tracking"][1]
            assert (await client.get("/api/orders/a/events")).status_code == 429
            assert (await post("/api/orders/a/cancel")).status_code == 200

    asyncio.run(scenario())


@pytest.mark.parametrize("origin", ["*", "http://plain.invalid", "https://demo.invalid/path", ""])
def test_rejects_insecure_cors(origin):
    with pytest.raises(RuntimeError, match="ALLOWED_ORIGINS"):
        Settings(_env_file=None, app_env="production", database_url="postgresql://localhost/demo",
                 jwt_secret="x" * 48, allowed_origins=origin).validate_runtime()
