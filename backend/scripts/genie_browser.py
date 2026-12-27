"""Local only. Serve the built app alongside the real API and capture isolated browser views."""

import sys
import threading
import time
import os
from pathlib import Path

os.environ["MCP_BASE_URL"] = "http://127.0.0.1:8017"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from starlette.responses import FileResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles
import uvicorn
from app.main import app

dist = Path("../frontend/dist")
out = Path("../docs/screenshots")
out.mkdir(exist_ok=True)
app.router.routes[0:0] = [
    Route("/app", lambda request: FileResponse(dist / "index.html")),
    *[Route(path, lambda request: FileResponse(dist / "index.html")) for path in (
        "/", "/login", "/signup", "/onboarding", "/discover", "/preferences", "/orders"
    )],
    Mount("/assets", app=StaticFiles(directory=dist / "assets")),
]
server = uvicorn.Server(
    uvicorn.Config(app, host="127.0.0.1", port=8017, log_level="warning", access_log=False)
)
thread = threading.Thread(target=server.run, daemon=True)
thread.start()
while not server.started and thread.is_alive():
    time.sleep(0.1)
base = "http://127.0.0.1:8017"
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.on("pageerror", lambda error: print(type(error).__name__))
    page.goto(base + "/", wait_until="networkidle")
    page.get_by_text("Your cravings", exact=False).wait_for(timeout=30000)
    page.screenshot(path=out / "landing-desktop.png")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base + "/", wait_until="networkidle")
    assert page.evaluate("document.documentElement.scrollWidth<=390")
    page.screenshot(path=out / "landing-mobile.png")
    page.set_viewport_size({"width": 1440, "height": 900})
    token = page.request.post(
        base + "/api/eval/token", data={"allergens": ["peanut"], "budget": 300}
    ).json()["token"]
    page.goto(base + "/app")
    page.evaluate("(t)=>sessionStorage.setItem('twiggy_token',t)", token)
    page.goto(base + "/app", wait_until="networkidle")
    page.get_by_text("Hi Evaluation", exact=False).wait_for(timeout=60000)
    page.screenshot(path=out / "genie.png")
    page.set_viewport_size({"width": 390, "height": 844})
    assert not page.locator(".threads").is_visible()
    page.get_by_label("History", exact=True).click()
    page.locator(".threads.shown").wait_for()
    page.keyboard.press("Escape")
    assert not page.locator(".threads").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth<=390")
    page.screenshot(path=out / "genie-mobile.png")
    page.locator("header .mobile").last.click()
    page.locator(".basket.shown").wait_for()
    page.get_by_label("Close cart").click()
    page.get_by_label("Message Genie").fill("Make it two.")
    page.get_by_label("Send", exact=True).click()
    page.get_by_text("Which dish do you mean?").wait_for(timeout=90000)
    page.screenshot(path=out / "genie-clarification.png")
    print("Browser smoke passed")
    browser.close()
server.should_exit = True
thread.join(5)
