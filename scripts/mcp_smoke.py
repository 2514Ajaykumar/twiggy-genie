import asyncio
import os

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


def as_text(result):
    return [getattr(item, "text", str(item)) for item in result.content]


def parse_first_json(result):
    import json
    for item in as_text(result):
        try:
            return json.loads(item)
        except json.JSONDecodeError:
            pass
    return None


async def main() -> None:
    base_url = os.getenv("TWIGGY_API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    async with httpx.AsyncClient(timeout=30) as rest:
        response = await rest.post(
            f"{base_url}/api/eval/token",
            json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500},
        )
        response.raise_for_status()
        token = response.json()["token"]

    async with streamablehttp_client(
        f"{base_url}/mcp",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json, text/event-stream"},
    ) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            initialize = await session.initialize()
            tools = await session.list_tools()
            names = sorted(tool.name for tool in tools.tools)
            print("protocol", initialize.protocolVersion)
            print("tools", names)

            search = await session.call_tool("search_restaurants", {"limit": 5})
            print("search", search.isError, getattr(search, "structuredContent", None))
            print("search_text", as_text(search))

            menu = await session.call_tool("get_menu", {"restaurant_id": "R031"})
            print("menu", menu.isError, getattr(menu, "structuredContent", None))

            add = await session.call_tool("add_to_cart", {"dish_id": "D0753", "quantity": 1})
            print("add", add.isError, getattr(add, "structuredContent", None))

            cart = await session.call_tool("view_cart", {})
            print("cart", cart.isError, getattr(cart, "structuredContent", None))

            preview = await session.call_tool("preview_order", {})
            print("preview", preview.isError, getattr(preview, "structuredContent", None))

            structured = getattr(preview, "structuredContent", None)
            parsed_preview = parse_first_json(preview)
            confirmation_id = structured.get("confirmation_id") if structured else (parsed_preview or {}).get("confirmation_id")
            if not confirmation_id:
                for content in preview.content:
                    text = getattr(content, "text", "")
                    if "confirmation_id" in text:
                        print("preview text", text)
                return

            placed = await session.call_tool("place_order", {"confirmation_id": confirmation_id})
            print("place", placed.isError, getattr(placed, "structuredContent", None))

            placed_structured = getattr(placed, "structuredContent", None)
            parsed_placed = parse_first_json(placed)
            order_id = placed_structured.get("order_id") if placed_structured else (parsed_placed or {}).get("order_id")
            if order_id:
                tracked = await session.call_tool("track_order", {"order_id": order_id})
                print("track", tracked.isError, getattr(tracked, "structuredContent", None))
                cancelled = await session.call_tool("cancel_order", {"order_id": order_id})
                print("cancel", cancelled.isError, getattr(cancelled, "structuredContent", None))

                replay = await session.call_tool("place_order", {"confirmation_id": confirmation_id})
                print("replay", replay.isError, getattr(replay, "structuredContent", None))
                print("replay_result", parse_first_json(replay))


if __name__ == "__main__":
    asyncio.run(main())
