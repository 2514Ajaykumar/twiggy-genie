"""One ASGI worker per instance. Limits are shared across users and IPs."""
import asyncio
import time
from collections import deque

from starlette.datastructures import Headers
from starlette.responses import JSONResponse


class PublicLimits:
    # Rolling minute quota, simultaneous requests (including streaming).
    limits = {"auth": (120, 4), "chat": (60, 4), "mcp": (900, 10), "api": (600, 8),
              "tracking": (120, 8)}
    max_bytes = 64 * 1024

    def __init__(self, app, origins):
        self.app = app
        self.origins = frozenset(origins)
        self.active = dict.fromkeys(self.limits, 0)
        self.recent = {name: deque() for name in self.limits}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope["path"].rstrip("/")
        if path == "/health" or (scope["method"] == "OPTIONS" and not path.startswith("/mcp")):
            return await self.app(scope, receive, send)

        async def reject(status):
            headers = {"Retry-After": "60"} if status == 429 else {}
            await JSONResponse({"detail": "Request rejected"}, status, headers)(scope, receive, send)

        headers = Headers(scope=scope)
        origins = headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0] not in self.origins):
            return await reject(403)
        if path.startswith("/mcp"):
            group = "mcp"
        elif path.startswith("/api/orders/") and path.endswith("/events"):
            group = "tracking"
        elif path.startswith(("/api/auth", "/api/eval")):
            group = "auth"
        elif path.startswith("/api/chat/") and scope["method"] == "POST" and path.endswith(("/messages", "/confirm")):
            group = "chat"
        else:
            group = "api"
        recent = self.recent[group]
        now = time.monotonic()
        while recent and recent[0] <= now - 60:
            recent.popleft()
        quota, slots = self.limits[group]
        if len(recent) >= quota or self.active[group] >= slots:
            return await reject(429)
        recent.append(now)
        self.active[group] += 1
        try:
            size = headers.get("content-length", "0")
            if not size.isdecimal() or len(size) > 10 or int(size) > self.max_bytes:
                return await reject(413)
            body = bytearray()
            try:
                async with asyncio.timeout(10):
                    while True:
                        event = await receive()
                        if event["type"] == "http.disconnect":
                            return
                        body.extend(event.get("body", b""))
                        if len(body) > self.max_bytes:
                            return await reject(413)
                        if not event.get("more_body"):
                            break
            except TimeoutError:
                return await reject(408)

            async def replay():
                nonlocal body
                if body is None:
                    return await receive()
                data, body = bytes(body), None
                return {"type": "http.request", "body": data, "more_body": False}

            await self.app(scope, replay, send)
        finally:
            self.active[group] -= 1
