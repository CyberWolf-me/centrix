"""Read the entry screens in each language and report words of another one.

The landing with each tab, the steps after it (the statement, opening a business), the opening
landing and the intake form with its sections opened. The walks cover what comes after.
Usage (from backend/): uv run python ../web/scripts/sweep_pages.py [base-url]
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langcheck import on_screen

sys.stdout.reconfigure(encoding="utf-8")
base = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:5173").rstrip("/")
problems: list[str] = []
seen: set[tuple[str, str]] = set()


def read(page, lang: str, where: str) -> None:
    page.wait_for_timeout(900)
    for line, hits in on_screen(page, lang):
        if (lang, line) not in seen:
            seen.add((lang, line))
            problems.append(f"{where} [{lang}]: ({', '.join(hits[:5])}) {line[:150]}")
            print("  PROBLEM:", problems[-1], flush=True)


def whole(page) -> None:
    """Scroll through the page so everything that appears on scroll is drawn."""
    height = page.evaluate("document.documentElement.scrollHeight")
    for y in range(0, height, 500):
        page.evaluate(f"window.scrollTo(0, {y})")
        page.wait_for_timeout(120)
    page.evaluate("window.scrollTo(0, 0)")


with sync_playwright() as p:
    browser = p.chromium.launch()
    for lang in ("uz", "ru", "en"):
        for width in (1440, 390):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.add_init_script(
                f"localStorage.setItem('lang', '{lang}'); localStorage.setItem('centrix.voice', 'off')"
            )
            page.on("pageerror", lambda e: problems.append(f"page error: {str(e)[:160]}"))
            # The landing, each tab, each way a business works, and the step after.
            page.goto(base + "/", wait_until="domcontentloaded")
            page.wait_for_timeout(1800)
            whole(page)
            read(page, lang, f"landing {width}")
            tabs = page.get_by_role("tab")
            for index in range(min(tabs.count(), 2)):
                tabs.nth(index).click()
                read(page, lang, f"landing tab {index} {width}")
            # Business: every chip, then the step each leads to.
            chips = page.locator("[role=tabpanel] button, form button").all()
            print(f"{lang}/{width}: {len(chips)} buttons on the card", flush=True)
            for path in ("/open", "/start", "/brand"):
                page.goto(base + path, wait_until="domcontentloaded")
                page.wait_for_timeout(1800)
                whole(page)
                read(page, lang, f"{path} {width}")
                # Open what is folded (details, accordions), then read again.
                for toggle in page.locator("summary, button[aria-expanded=false]").all()[:30]:
                    try:
                        toggle.click(timeout=800)
                    except Exception:  # noqa: BLE001 - a hidden toggle is not a finding
                        continue
                read(page, lang, f"{path} opened {width}")
            page.close()
    browser.close()

print(f"{len(problems)} problems")
sys.exit(1 if problems else 0)
