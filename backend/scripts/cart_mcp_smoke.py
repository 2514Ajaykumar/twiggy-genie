"""Live rollback and isolation checks. No model call and no order placement."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import genie_smoke as web
from app.mcp.client import TwiggyMcpAdapter


async def check():
    web.start(500)
    async with TwiggyMcpAdapter(web.base, web.client.headers["Authorization"][7:]) as adapter:

        async def invoke(name, **args):
            response = await adapter.call(name, args)
            data = response["result"]
            print(name, response["tool_call_ms"], data.get("error", {}).get("code"), flush=True)
            return data

        rows = (await invoke("search_restaurants", limit=50))["restaurants"]
        pair = next(r["matching_dishes"] for r in rows if len(r["matching_dishes"]) >= 2)
        a, b = pair[:2]
        limit = max(a["price"], b["price"])
        original = await invoke("add_to_cart", dish_id=a["dish_id"], explicit_budget=limit)
        assert original["total"] == a["price"]
        bad = await invoke(
            "replace_cart_item", old_dish_id=a["dish_id"], new_dish_id=b["dish_id"], quantity=20
        )
        assert bad["error"]["code"] == "BUDGET_EXCEEDED"
        assert (await invoke("view_cart"))["items"] == original["items"]
        changed = await invoke("replace_cart_item", old_dish_id=a["dish_id"], new_dish_id=b["dish_id"])
        assert changed["items"][0]["dish_id"] == b["dish_id"]
        over = await invoke("update_cart_item", dish_id=b["dish_id"], quantity=20)
        assert over["error"]["code"] == "BUDGET_EXCEEDED"
    body = dict(version=0, turn_id=str(uuid4()), message="Review order")

    def submit(_):
        return web.client.post(web.path + "/messages", json=body)

    with ThreadPoolExecutor(2) as pool:
        attempts = list(pool.map(submit, [1, 2]))
    assert sorted(res.status_code for res in attempts) == [200, 409]
    assert any("confirmation_required" in res.text for res in attempts)
    assert not any("confirmation_id" in res.text for res in attempts)
    print("Rollback, atomic substitution and duplicate protection passed")


if __name__ == "__main__":
    asyncio.run(check())
