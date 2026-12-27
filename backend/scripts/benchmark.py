"""Serial loopback benchmark, isolated eval identities. Run in a dedicated process."""

import json
import logging
import os
import threading
import time
from collections import Counter
from functools import wraps
from inspect import iscoroutinefunction
from uuid import uuid4
from sqlalchemy import event
import chat_mcp_smoke as smoke
from app.db.session import engine
from app.api import chat
from app.mcp import server, middleware
from app.agent.orchestrator import Agent
from mcp import ClientSession
import uvicorn

clock = time.perf_counter
web = smoke.web
stats = Counter()


def record(key, start):
    stats[key] += (clock() - start) * 1000
    stats[key + "_n"] += 1


def instrument(owner, name, key):
    original = getattr(owner, name)

    @wraps(original)
    def sync(*a, **kw):
        start = clock()
        try:
            return original(*a, **kw)
        finally:
            record(key, start)

    @wraps(original)
    async def asynchronous(*a, **kw):
        start = clock()
        try:
            return await original(*a, **kw)
        finally:
            record(key, start)

    setattr(owner, name, asynchronous if iscoroutinefunction(original) else sync)


@event.listens_for(engine, "before_cursor_execute")
def before(conn, cursor, sql, parameters, ctx, many):
    ctx.started = clock()


@event.listens_for(engine, "after_cursor_execute")
def after(conn, cursor, sql, parameters, ctx, many):
    record("sql", ctx.started)


def measure(label, message, version):
    stats.clear()
    start = clock()
    result = {}
    tools = []
    with web.client.stream(
        "POST", web.path + "/messages", json=dict(turn_id=str(uuid4()), message=message, version=version)
    ) as stream:
        stream.raise_for_status()
        for line in stream.iter_lines():
            if not line.startswith("data: "):
                continue
            e = json.loads(line[6:])
            kind = e["type"]
            result[kind] = e
            if kind == "tool_result":
                tools.append([e["name"], e["duration_ms"]])
            if kind != "message_start" and "first" not in stats:
                record("first", start)
            if kind == "message_start":
                record("admission", start)
    record("end", start)
    stats["load"] = result.get("message_done", {}).get("metrics", {}).get("conversation_load_ms", 0)
    stats["transport_setup"] = stats["enter"] - stats["initialize"]
    print(
        json.dumps(
            dict(
                turn=label,
                tools=tools,
                ms={
                    k: round(v, 1)
                    for k, v in stats.items()
                    if not k.endswith("_n") or k in ("sql_n", "pool_n", "connect_n", "discover_n")
                },
                models=result.get("message_done", {}).get("metrics", {}).get("model_calls"),
            )
        ),
        flush=True,
    )
    assert "error" not in result and "message_done" in result
    return result


if __name__ == "__main__":
    logging.disable(logging.INFO)
    if os.environ.get("TWIGGY_TEMP_PG") == "1":
        from sqlalchemy.engine import make_url
        from app.core.config import get_settings

        assert make_url(get_settings().sqlalchemy_url).host == "127.0.0.1"
        web.base = "http://127.0.0.1:8019"
        chat.settings.mcp_base_url = web.base
        web.client.base_url = web.base
    chat.create_provider = smoke.Controlled
    instrument(type(engine.pool), "connect", "pool")
    instrument(engine.dialect, "connect", "connect")
    instrument(engine.dialect, "do_commit", "commit")
    instrument(engine.dialect, "do_rollback", "rollback")
    instrument(ClientSession, "initialize", "initialize")
    instrument(ClientSession, "list_tools", "discover")
    instrument(chat.TwiggyMcpAdapter, "__aenter__", "enter")
    instrument(server, "preview_order_shared", "preview")
    instrument(server, "place_order_shared", "placement")
    instrument(Agent, "current", "approval")

    original = chat.run_in_threadpool

    async def timed(fn, *args, **kwargs):
        start = clock()
        try:
            return await original(fn, *args, **kwargs)
        finally:
            if fn.__name__ == "persist":
                record("persist", start)
            elif fn.__name__ == "active_user":
                record("mcp_auth", start)

    chat.run_in_threadpool = middleware.run_in_threadpool = timed
    auth = chat.claim_turn_user
    instrument(chat, "claim_turn_user", "auth")
    smoke.app.dependency_overrides[auth] = chat.claim_turn_user

    class OutputTimer:
        async def __call__(self, scope, receive, send):
            async def out(message):
                t = clock()
                await send(message)
                if scope.get("path", "").endswith("/messages"):
                    record("asgi_send", t)

            await smoke.app(scope, receive, out)

    runner = uvicorn.Server(
        uvicorn.Config(
            OutputTimer(),
            host="127.0.0.1",
            port=8019 if os.environ.get("TWIGGY_TEMP_PG") == "1" else smoke.port,
            log_level="warning",
            access_log=False,
        )
    )
    thread = threading.Thread(target=runner.run, daemon=True)
    thread.start()
    while not runner.started and thread.is_alive():
        time.sleep(0.1)
    if not runner.started:
        raise RuntimeError("Benchmark port unavailable")
    try:
        for i in range(3):
            web.start()
            if i == 0:
                engine.dispose()
            prefix = "cold" if not i else "warm" + str(i)
            a = measure(
                prefix + " preview",
                "Please order something spicy under Rs.300 that arrives within 30 minutes. No peanuts.",
                0,
            )
            assert a["confirmation_required"]["preview"]["total"] <= 300
            assert not web.client.get("/api/orders").json()["items"]
            b = measure(prefix + " confirmation", "Yes, place the order.", 1)
            assert b["order_placed"]["order"]["total"] == a["confirmation_required"]["preview"]["total"]
            assert len(web.client.get("/api/orders").json()["items"]) == 1
    finally:
        runner.should_exit = True
        thread.join(5)
