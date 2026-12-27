"""Isolated live MCP/Neon test. Only the model is replaced, in this test process."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import asyncio
import json
import threading
import time
import uvicorn
import os

port = int(os.environ.get("CONTROLLED_SMOKE_PORT", "8016"))
os.environ["SMOKE_URL"] = f"http://127.0.0.1:{port}"
os.environ["MCP_BASE_URL"] = os.environ["SMOKE_URL"]
import genie_smoke as web
from app.api import chat
from app.main import app
from app.mcp.client import TwiggyMcpAdapter


class Controlled:
    model_name = "controlled-test-only"

    def __init__(self, settings):
        self.dish = None

    async def stream(self, messages, tools):
        request = messages[0]["request"]["request"]
        if len(messages) == 1:
            yield "call", ("search_restaurants", {}, None)
        elif len(messages) == 2:
            matches = messages[-1]["results"][0]["response"]["matches"]
            if "15 portions" in request:
                dish = max(matches, key=lambda x: x["price"])
                assert dish["price"] * 15 > 2000
                yield "call", ("add_to_cart", dict(dish_id=dish["dish_id"], quantity=15), None)
            else:
                dish = min(matches, key=lambda x: x["price"])
                yield "call", ("add_to_cart", dict(dish_id=dish["dish_id"]), None)
        else:
            yield "call", ("preview_order", {}, None)


async def track(order):
    async with TwiggyMcpAdapter(web.base, web.client.headers["Authorization"][7:]) as adapter:
        print(await adapter.discover_tools())
        data = (await adapter.call("track_order", dict(order_id=order["order_id"])))["result"]
        assert data["total"] == order["total"]
        print(data["order_id"], data["status"], data["total"])


def run():
    web.start()
    a = web.send("Please order something spicy under Rs.300 that arrives within 30 minutes. No peanuts.")
    assert not web.client.get("/api/orders").json()["items"]
    assert a["confirmation_required"]["preview"]["total"] <= 300
    order = web.send("Yes, place the order.")["order_placed"]["order"]
    assert len(web.client.get("/api/orders").json()["items"]) == 1
    asyncio.run(track(order))
    previous = web.path
    web.start(400)
    assert web.client.get(previous).status_code == 404
    preview = web.send("Order 15 portions of any suitable meal")["confirmation_required"]
    assert preview["preview"]["total"] > 2000
    for stage in ["DEFAULT_BUDGET", "HIGH_VALUE"]:
        preview = web.send(nonce=preview["nonce"])["approval_required"]
        assert preview["stage"] == stage
        assert not web.client.get("/api/orders").json()["items"]
    order = web.send(nonce=preview["nonce"])["order_placed"]["order"]
    asyncio.run(track(order))
    print("MCP smoke passed", flush=True)


if __name__ == "__main__":
    chat.create_provider = Controlled
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", access_log=False)
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started and thread.is_alive():
        time.sleep(0.1)
    if not server.started:
        raise RuntimeError("Smoke server did not start")
    try:
        run()
        if os.environ.get("TWIGGY_TEMP_PG") == "1":
            from cart_mcp_smoke import check

            asyncio.run(check())
    finally:
        server.should_exit = True
        thread.join(5)
