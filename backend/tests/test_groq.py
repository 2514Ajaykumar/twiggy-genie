"""Offline adapter tests, no credential or database required."""

import asyncio
from types import SimpleNamespace as Obj
from unittest.mock import AsyncMock
import groq
import httpx
import pytest
from app.agent.provider import create_provider, Gemini, Failure
from app.agent.groq_provider import GroqProvider
from app.core.config import Settings

TOOL = dict(
    name="view_cart",
    description="View cart",
    parameters_json_schema={"type": "object", "properties": {}},
)


def adapter():
    return create_provider(
        Settings(_env_file=None, llm_provider="groq", groq_api_key="test-secret")
    )


async def consume(provider, message):
    return [item async for item in provider.stream([message], [TOOL])]


def test_explicit_selection():
    assert isinstance(adapter(), GroqProvider)
    assert isinstance(create_provider(Settings(_env_file=None, llm_provider="gemini")), Gemini)
    with pytest.raises(ValueError):
        Settings(_env_file=None, llm_provider="unknown")
    with pytest.raises(Failure, match="GROQ_API_KEY"):
        asyncio.run(
            consume(
                create_provider(Settings(_env_file=None, llm_provider="groq", groq_api_key="")),
                {"request": {}},
            )
        )


def chunk(name=None, args=None, reason=None, text=None, usage=None, index=0):
    part = Obj(index=index, id="call1" if name else None, function=Obj(name=name, arguments=args))
    delta = Obj(content=text, reasoning="private", tool_calls=[part] if args is not None else [])
    return Obj(
        usage=None,
        x_groq=Obj(usage=usage),
        choices=[Obj(index=0, delta=delta, finish_reason=reason)],
    )


def mock_stream(monkeypatch, batches):
    async def chunks(items):
        for item in items:
            yield item

    create = AsyncMock(side_effect=[chunks(batch) for batch in batches])
    monkeypatch.setattr(groq.resources.chat.completions.AsyncCompletions, "create", create)
    return create


def test_real_wire_shape_and_continuation(monkeypatch):
    usage = Obj(prompt_tokens=7, completion_tokens=4, total_tokens=11)
    create = mock_stream(
        monkeypatch,
        [
            [chunk("view_cart", "{"), chunk(args="}", reason="tool_calls", usage=usage)],
            [chunk(text="Hello"), chunk(text="!", reason="stop")],
        ],
    )
    p = adapter()
    first = asyncio.run(consume(p, {"request": {"request": "cart"}}))
    assert first == [
        ("usage", dict(input_tokens=7, output_tokens=4, total_tokens=11)),
        ("call", ("view_cart", {}, "call1")),
    ]
    second = asyncio.run(consume(p, {"results": [dict(id="call1", response={"total": 50})]}))
    assert second == [("text", "Hello"), ("text", "!")]
    request = create.call_args.kwargs
    assert request["messages"][-1] == dict(
        role="tool", tool_call_id="call1", content='{"total":50}'
    )
    assert request["tools"][0]["function"]["parameters"] == TOOL["parameters_json_schema"]
    assert request["stream"] and not request["parallel_tool_calls"]


@pytest.mark.parametrize(
    "batch",
    [
        [chunk("view_cart", "{", reason="tool_calls")],
        [chunk("view_cart", "{}", reason="length")],
        [chunk("view_cart", "[]", reason="tool_calls")],
        [chunk("view_cart", "{}"), chunk("view_cart", "{}", reason="tool_calls", index=1)],
    ],
)
def test_invalid_call_never_dispatched(monkeypatch, batch):
    mock_stream(monkeypatch, [batch])
    with pytest.raises(Failure):
        asyncio.run(consume(adapter(), {"request": {}}))


@pytest.mark.parametrize("status", [401, 429, 503, None])
def test_failure_is_sanitized_and_not_retried(monkeypatch, status):
    request = httpx.Request("POST", "https://example.invalid")
    if status:
        error = groq.RateLimitError if status == 429 else groq.APIStatusError
        exc = error("test-secret", response=httpx.Response(status, request=request), body=None)
    else:
        exc = groq.APITimeoutError(request=request)
    create = AsyncMock(side_effect=exc)
    monkeypatch.setattr(groq.resources.chat.completions.AsyncCompletions, "create", create)
    with pytest.raises(Failure) as info:
        asyncio.run(consume(adapter(), {"request": {}}))
    assert "test-secret" not in str(info.value)
    assert (str(status) if status else "timed out") in str(info.value)
    create.assert_awaited_once()


def test_rate_limit_inside_stream(monkeypatch):
    async def broken():
        yield chunk("view_cart", "{}")
        raise groq.APIError(
            "rate limit test-secret",
            httpx.Request("POST", "https://example.invalid"),
            body={"code": "rate_limit_exceeded"},
        )

    create = AsyncMock(return_value=broken())
    monkeypatch.setattr(groq.resources.chat.completions.AsyncCompletions, "create", create)
    with pytest.raises(Failure, match="429") as exc:
        asyncio.run(consume(adapter(), {"request": {}}))
    assert "test-secret" not in str(exc.value)
    create.assert_awaited_once()


@pytest.mark.parametrize("streamed", [True, False])
def test_malformed_tool_rejection_is_typed_and_never_replayed(monkeypatch, streamed):
    from app.agent.provider import MalformedToolCall

    request = httpx.Request("POST", "https://example.invalid")
    body = {"code": "tool_use_failed"}

    async def broken():
        yield chunk("add_to_cart", "{")
        raise groq.APIError("sensitive", request, body=body)

    create = (
        AsyncMock(return_value=broken())
        if streamed
        else AsyncMock(
            side_effect=groq.APIStatusError(
                "sensitive", response=httpx.Response(400, request=request), body=body
            )
        )
    )
    monkeypatch.setattr(groq.resources.chat.completions.AsyncCompletions, "create", create)
    with pytest.raises(MalformedToolCall) as error:
        asyncio.run(consume(adapter(), {"request": {}}))
    assert "sensitive" not in str(error.value)
    create.assert_awaited_once()
