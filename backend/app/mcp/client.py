import time
from copy import deepcopy
from functools import lru_cache
from urllib.parse import urlsplit

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# Only this application's role-independent declarations are cached.
# A process restart or a change of endpoint/protocol/server version invalidates them.
_schema_cache = {}


@lru_cache(maxsize=1)
def _loopback_context():
    # HTTPX constructs TLS configuration even for plain loopback HTTP.
    # Share only the verification context, never a client or authenticated transport.
    return httpx.create_ssl_context(trust_env=False)


def _loopback_client(**kwargs):
    return httpx.AsyncClient(**kwargs, trust_env=False, verify=_loopback_context())


class TwiggyMcpAdapter:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/").removesuffix("/mcp")
        self.token = token
        self._http_context = None
        self._session_context = None
        self.session: ClientSession | None = None

    async def __aenter__(self):
        endpoint = urlsplit(self.base_url)
        options = {}
        if endpoint.scheme == "http" and endpoint.hostname in ("localhost", "127.0.0.1", "::1"):
            options["httpx_client_factory"] = _loopback_client
        self._http_context = streamablehttp_client(
            f"{self.base_url}/mcp",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/json, text/event-stream",
            },
            **options,
        )
        read_stream, write_stream, _ = await self._http_context.__aenter__()
        self._session_context = ClientSession(read_stream, write_stream)
        self.session = await self._session_context.__aenter__()
        try:
            init = await self.session.initialize()
            self.schema_key = (self.base_url, init.protocolVersion, init.serverInfo.version)
        except BaseException:
            await self.__aexit__(None, None, None)
            raise
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        try:
            if self._session_context:
                await self._session_context.__aexit__(None, None, None)
        finally:
            if self._http_context:
                await self._http_context.__aexit__(None, None, None)

    async def declarations(self):
        from app.agent.registry import discover

        cached = _schema_cache.get(self.schema_key)
        if cached is None or time.monotonic() >= cached[0]:
            data = discover((await self.session.list_tools()).tools)
            _schema_cache.clear()
            _schema_cache[self.schema_key] = time.monotonic() + 300, data
        return deepcopy(_schema_cache[self.schema_key][1])

    async def discover_tools(self) -> list[str]:
        if self.session is None:
            raise RuntimeError("MCP session is not connected")
        result = await self.session.list_tools()
        return sorted(tool.name for tool in result.tools)

    async def call(self, name: str, arguments: dict | None = None) -> dict:
        if self.session is None:
            raise RuntimeError("MCP session is not connected")
        started = time.perf_counter()
        result = await self.session.call_tool(name, arguments or {})
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        for content in result.content:
            text = getattr(content, "text", None)
            if text:
                import json

                try:
                    return {
                        "result": json.loads(text),
                        "tool_call_ms": elapsed_ms,
                        "protocol_error": result.isError,
                    }
                except json.JSONDecodeError:
                    return {"result": text, "tool_call_ms": elapsed_ms, "protocol_error": result.isError}
        return {
            "result": getattr(result, "structuredContent", None),
            "tool_call_ms": elapsed_ms,
            "protocol_error": result.isError,
        }
