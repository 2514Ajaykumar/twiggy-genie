"""Opt-in Chrome + Groq regression on a disposable local cluster. Run from backend."""
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

import httpx
from checkout_races import temporary_postgres


def exercise(browser, base, api):
    def account():
        response = api.post("/api/eval/token", json=dict(
            city="Bengaluru", diet="veg", allergens=["peanut"], budget=800))
        return response.raise_for_status().json()["token"]

    token, other = account(), account()
    auth = {"Authorization": "Bearer " + token}
    stranger = {"Authorization": "Bearer " + other}

    def get(path, headers=auth):
        return api.get("/api/" + path, headers=headers).raise_for_status().json()

    def chat():
        path = "/api/chat/conversations"
        return path + "/" + api.post(path, headers=auth).raise_for_status().json()["id"]

    def send(path, version, message):
        response = api.post(path + "/messages", headers=auth, json=dict(
            message=message, turn_id=str(uuid4()), version=version)).raise_for_status()
        events = {e["type"]: e for line in response.iter_lines() if line.startswith("data: ")
                  for e in [json.loads(line[6:])]}
        metrics = events["message_done"]["metrics"]
        print("turn", version, metrics["model_calls"], metrics["tool_calls"],
              metrics["latency_ms"], sum(u["total_tokens"] for u in metrics["usage"]), flush=True)
        assert "error" not in events
        return events

    if "--browser" in sys.argv:
        return ui(browser, base, api, token, auth, stranger, get)
    path = chat()
    first = send(path, 0, "300 rupaye ke andar kuch spicy veg suggest karo.")
    assert first["message_done"]["metrics"]["usage"]
    cards = first["recommendations"]["items"]
    assert cards and all(x["price"] <= 300 and x["diet_type"] == "veg" and
                         x["spice_level"] >= 3 and "peanut" not in x["declared_allergens"] for x in cards)
    assert not get("cart")["items"]
    second = send(path, 1, "Peanuts nahi chahiye.")
    assert "peanut" in second["constraints_updated"]["constraints"]["excluded_allergens"]
    mild = send(path, 2, "Paneer ki jagah kuch kam spicy batao.")
    assert all(x["spice_level"] <= 2 and "paneer" not in x["name"].lower()
               for x in mild["recommendations"]["items"])
    assert not get("cart")["items"]
    path = chat()
    send(path, 0, "Add dish D0001 and preview")
    send(path, 1, "Isko do kar do.")
    assert get("cart")["total"] == 686
    assert "confirmation_required" in send(path, 2, "Haan, order kar do.")
    send(path, 3, "Haan")
    assert not get("orders")["items"]
    api.delete("/api/cart", headers=auth).raise_for_status()
    print("Hinglish passed", flush=True)
    if "--chat" not in sys.argv:
        ui(browser, base, api, token, auth, stranger, get)


def ui(browser, base, api, token, auth, stranger, get):
    output = Path("../docs/phase9")
    output.mkdir(exist_ok=True)
    page = browser.new_page(viewport=dict(width=1440, height=900))
    page.set_default_timeout(20000)
    page.goto(base)
    page.evaluate("(t)=>sessionStorage.setItem('twiggy_token',t)", token)
    page.goto(base + "/app")
    page.locator(".picks > button").first.wait_for()
    composer = page.get_by_label("Message Genie")

    def place():
        composer.fill("Add dish D0001 and preview")
        page.get_by_label("Send", exact=True).click()
        page.get_by_role("button", name="Confirm order").last.click()
        page.locator(".tracking").get_by_text("PLACED", exact=True).first.wait_for()
        return get("orders")["items"][0]["id"]

    oid = place()
    stream = "/api/orders/" + oid + "/events"
    assert api.get(stream).status_code == 401
    assert api.get(stream, headers=stranger).status_code == 404
    api.post("/api/orders/" + oid + "/cancel", headers=auth).raise_for_status()
    page.get_by_text("CANCELLED", exact=True).first.wait_for()
    assert len(api.get(stream, headers=auth).text.splitlines()[::2]) == 1
    assert get("suggestions?hour=9")["count"] == 0
    oid = place()
    track = page.locator(".tracking").last
    for stage in ["ACCEPTED", "PREPARING", "OUT FOR DELIVERY", "DELIVERED"]:
        track.get_by_text(stage, exact=True).first.wait_for(timeout=55000)
        print(stage, flush=True)
        if stage == "PREPARING":
            track.scroll_into_view_if_needed()
            page.screenshot(path=output / "tracking.png")
            page.reload()
            page.locator(".threads nav button").first.click()
            track.get_by_text("PREPARING", exact=True).first.wait_for()
    picks = get("suggestions?hour=9")
    assert picks["count"] == 1 and picks["items"][0]["id"] == "D0001"
    assert picks["favorite"] == picks["items"][0]["restaurant"] and picks["typical"] == 343
    assert not get("suggestions?hour=9", stranger)["count"]
    api.patch("/api/profile", headers=auth, json={"default_budget":300}).raise_for_status()
    cheaper = get("suggestions?hour=17")
    assert cheaper["meal"] == "Evening snack" and cheaper["items"]
    assert all(x["price"] <= 300 and x["id"] != "D0001" for x in cheaper["items"])
    api.patch("/api/profile", headers=auth, json={"default_budget":800}).raise_for_status()
    page.get_by_text("New conversation", exact=True).click()
    composer.fill("Show me my usual")
    page.get_by_label("Send", exact=True).click()
    page.locator("button.meal").first.wait_for()
    assert not get("cart")["items"]
    page.evaluate("""() => {
        window.speechSynthesis.speak = u => window.readback = u.text
        window.speechSynthesis.cancel = () => window.stopped = true
    }""")
    page.get_by_text("Read aloud", exact=True).click()
    assert "delivered orders" in page.evaluate("readback")
    page.evaluate("window.stopped=false")
    page.get_by_text("Stop speaking", exact=True).click()
    assert page.evaluate("window.stopped")
    page.reload()
    page.locator(".picks > button").first.wait_for()
    for width, height in [(1440,900),(390,844)]:
        page.set_viewport_size(dict(width=width, height=height))
        page.wait_for_timeout(300)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.screenshot(path=output / f"picks-{width}.png")
    page.locator(".picks summary").click()
    page.get_by_text("Clear memory").click()
    page.locator(".picks summary").wait_for(state="detached")
    assert not get("suggestions?hour=9")["count"]
    assert len(get("orders")["items"]) == 2
    # Controlled browser API events exercise the UI without recording microphone audio.
    page.add_init_script("""
        window.SpeechRecognition = class {
          start(){window.recognition=this}
          abort(){}
        }
    """)
    page.reload()
    page.get_by_label("Speech language").select_option("hi-IN")
    page.get_by_text("Dictate", exact=True).click()
    assert page.evaluate("recognition.lang") == "hi-IN"
    page.evaluate("""() => {
      recognition.onresult({results:[[{transcript:'Confirm order'}]]})
      recognition.onend()
    }""")
    assert composer.input_value() == "Confirm order"
    composer.fill("Edited")
    assert not page.locator("article").count() and len(get("orders")["items"]) == 2
    page.get_by_text("Dictate", exact=True).click()
    page.evaluate("() => { recognition.onerror({error:'not-allowed'}); recognition.onend() }")
    page.get_by_text("Microphone denied. Type instead.").wait_for()
    page.evaluate("() => { window.SpeechRecognition = window.webkitSpeechRecognition = undefined }")
    composer.fill("Fallback")
    page.get_by_text("Dictation unavailable", exact=False).wait_for()
    assert composer.is_editable()
    print("Memory, cancellation, ownership, timeline and viewports passed", flush=True)


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    with temporary_postgres() as url:
        os.environ.update(DATABASE_URL=url, TWIGGY_TEMP_PG="1")
        from alembic import command
        from alembic.config import Config
        command.upgrade(Config("alembic.ini"), "head")
        from seed import seed
        from groq_smoke import BASE, server, sync_playwright
        assert seed() == (120, 3000)
        thread = threading.Thread(target=server.run, daemon=True)
        thread.start()
        while thread.is_alive() and not server.started:
            time.sleep(0.1)
        assert server.started
        try:
            with sync_playwright() as pw, httpx.Client(base_url=BASE, timeout=90) as client:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                exercise(browser, BASE, client)
                browser.close()
        finally:
            server.should_exit = True
            thread.join(8)
