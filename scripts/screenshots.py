"""Drive every dashboard page in headless system Chrome; save screenshots and report browser errors.

Requires a running server (LUNA_URL, default http://127.0.0.1:8000). Usage: python scripts/screenshots.py [page ...]
"""
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = os.environ.get("LUNA_URL", "http://127.0.0.1:8000")
OUT = Path(__file__).resolve().parents[1] / "reports" / "screenshots"
PAGES = ["mission", "earth", "rocket", "lunar", "rover", "analytics", "methods"]


def shoot(page, name, full=False):
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)


def settle(page, seconds=2.5):
    try:
        page.wait_for_function("!document.querySelector('.spinner')", timeout=90000)
    except Exception:
        print("  still computing after 90 s")
    time.sleep(seconds)


def main(wanted):
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": 1600, "height": 960})
        errors = []
        page.on("console", lambda m: m.type == "error" and errors.append(m.text))
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("response", lambda r: r.status >= 400 and errors.append(f"HTTP {r.status} {r.url}"))
        for name in wanted:
            errors.clear()
            t0 = time.time()
            page.goto(f"{BASE}/#/{name}")
            time.sleep(1.5)
            settle(page, 3)
            shoot(page, name)
            shoot(page, f"{name}_full", full=True)
            if name == "mission":
                for text, label in (("Launch and ascent", "launch"), ("Translunar coast", "transfer"), ("Relay deployment", "relays")):
                    buttons = page.locator(".timeline .phase", has_text=text)
                    if buttons.count():
                        buttons.first.click()
                        time.sleep(1)
                        settle(page, 3)
                        shoot(page, f"mission_{label}")
            if name == "earth":
                for label, tab in (("population", "Population analytics"), ("traffic", "Conjunction awareness"), ("parking", "Parking-orbit report")):
                    page.get_by_role("button", name=tab).click()
                    time.sleep(1)
                    if label == "traffic":
                        page.get_by_role("button", name="Screen next 24 h").click()
                        time.sleep(2)
                    settle(page, 2)
                    page.locator(".tabs").scroll_into_view_if_needed()
                    page.evaluate("document.querySelector('.tabs').scrollIntoView()")
                    shoot(page, f"earth_{label}")
            if name == "rover":
                for overlay in ("Slope", "Illumination", "Relay availability"):
                    page.get_by_role("button", name=overlay, exact=True).click()
                    time.sleep(1.5)
                    shoot(page, f"rover_{overlay.split()[0].lower()}")
            print(f"{name}: {time.time() - t0:.1f} s, errors: {errors[:6] if errors else 'none'}")
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1:] or PAGES)
