import json
from contextlib import nullcontext
from types import SimpleNamespace as Obj
from unittest.mock import Mock, AsyncMock
import asyncio

import pytest
from app.core.config import Settings
from scripts.provider_diagnostic import diagnose, classify
from app.mcp.client import TwiggyMcpAdapter, _schema_cache


@pytest.mark.parametrize(
    "code,msg,category",
    [
        (400, "API key not valid", "credentials"),
        (403, "free tier needs billing", "billing"),
        (403, "permission denied", "access"),
        (429, "quota", "rate_limit"),
        (400, "tool unsupported", "capability"),
        (None, "DNS", "network"),
    ],
)
def test_errors(code, msg, category):
    exc = OSError(msg) if code is None else Obj(code=code, message=msg)
    assert classify(exc)[0] == category


def test_key_missing():
    factory = Mock()
    report = diagnose(Settings(_env_file=None, gemini_api_key=""), factory)
    assert not report["configured"]
    factory.assert_not_called()


def test_denial_stops_requests():
    client = Mock()
    client.models.list.return_value = [Obj(name="models/test")]
    error = Exception("sensitive")
    error.code = 403
    error.message = "billing sensitive"
    client.models.generate_content.side_effect = error
    report = diagnose(
        Settings(_env_file=None, gemini_api_key="sensitive", gemini_model="test"),
        lambda **kw: nullcontext(client),
    )
    assert report["discovery"]["listed"] and report["text"]["category"] == "billing"
    assert report["stream"] == "skipped" and report["usage"] == "skipped"
    assert "sensitive" not in json.dumps(report)
    client.models.generate_content.assert_called_once()


def test_continuation_and_usage():
    client = Mock()
    client.models.list.return_value = [Obj(name="models/test")]
    meta = Obj(prompt_token_count=1, candidates_token_count=2, total_token_count=3)
    response = Obj(
        text="731",
        usage_metadata=meta,
        model_version="test",
        function_calls=[Obj(name="get_test_value", id=None)],
        candidates=[Obj(content={})],
    )
    client.models.generate_content.return_value = response
    client.models.generate_content_stream.return_value = [response]
    report = diagnose(
        Settings(_env_file=None, gemini_api_key="test", gemini_model="test"),
        lambda **kw: nullcontext(client),
    )
    assert all(report[k]["ok"] for k in ("text", "function", "continuation", "stream"))
    assert report["usage"]["stream"]["total"] == 3
    assert client.models.generate_content.call_args.kwargs["contents"][-1].parts[
        0
    ].function_response.response == {"value": 731}


def test_schema_cache_never_shares_sessions_or_mutable_results():
    async def check():
        first, second = [TwiggyMcpAdapter("http://local", key) for key in ("a", "b")]
        for client in (first, second):
            client.schema_key = ("local", "protocol", "1")
            client.session = AsyncMock()
            client.session.list_tools.return_value = Obj(
                tools=[Obj(name="view_cart", description="view", inputSchema={})]
            )
        (await first.declarations()).clear()
        assert "view_cart" in await second.declarations()
        second.session.list_tools.assert_not_called()
        second.schema_key = ("local", "protocol", "2")
        await second.declarations()
        second.session.list_tools.assert_awaited_once()

    _schema_cache.clear()
    try:
        asyncio.run(check())
    finally:
        _schema_cache.clear()


def test_ping_only_idle_connections(monkeypatch):
    from app.db import session
    from sqlalchemy import exc

    now = session.monotonic()
    probe = Mock(return_value=True)
    monkeypatch.setattr(session.engine.dialect, "do_ping", probe)
    record = Obj(info={"returned_at": now})
    session.check_idle(None, record, None)
    probe.assert_not_called()
    record.info["returned_at"] = now - 15
    session.check_idle(None, record, None)
    probe.assert_called_once()
    record.info["returned_at"] = now - 15
    probe.return_value = False
    with pytest.raises(exc.DisconnectionError):
        session.check_idle(None, record, None)


def test_loopback_clients_do_not_share_credentials():
    from app.mcp.client import _loopback_client

    async def check():
        async with _loopback_client(headers={"Authorization": "one"}) as first:
            async with _loopback_client(headers={"Authorization": "two"}) as second:
                assert first.headers["Authorization"] == "one"
                assert second.headers["Authorization"] == "two"
                assert not first.follow_redirects

    asyncio.run(check())
