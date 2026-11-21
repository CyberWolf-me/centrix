"""Walk through the whole product in a real browser, the way the demo goes.

Landing -> "See an example" -> the research screen to the end -> "Open the report" -> the report's
overview -> the sidebar to Money -> change the rent (profit must move by exactly the rent change)
-> each view's own address (/market, /money, /taxes, /loan, /plan, /ask, /sources) shows that
view alone, at the top -> ask Centrix from the docked bar (it opens /ask) -> the PDF -> the landing
and the report at phone width: the drawer, no sideways scroll, the Ask Centrix bar. Button and
field names are read from the locale files, so the walk follows the copy. Saves a screenshot of
each step to web/.shots/walk-<lang>-*.png and reports console errors.

Usage (from backend/): uv run python ../web/scripts/walk.py [base-url] [--lang uz|ru|en] [--business ID]
--business walks a report that already exists (no new example, no research run); the rent is put
back as it was afterwards.
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from langcheck import on_screen

sys.stdout.reconfigure(encoding="utf-8")

base = next((a for a in sys.argv[1:] if a.startswith("http")), "http://localhost:5173").rstrip("/")
lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "uz"
existing = sys.argv[sys.argv.index("--business") + 1] if "--business" in sys.argv else None
if lang not in ("uz", "ru", "en"):
    sys.exit(f"unknown language: {lang} (uz, ru or en)")
web = Path(__file__).resolve().parent.parent
shots = web / ".shots"
shots.mkdir(exist_ok=True)
errors: list[str] = []
LANGS = ("uz", "ru", "en")


def label(key: str) -> str:
    """The text of a locale key in this language, read from web/src/locales/*.ts."""
    pattern = re.compile(r"'" + re.escape(key) + r"':\s*\[\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)',\s*'((?:[^'\\]|\\.)*)'")
    for file in sorted((web / "src" / "locales").glob("*.ts")):
        match = pattern.search(file.read_text(encoding="utf-8"))
        if match:
            return match.group(LANGS.index(lang) + 1).replace("\\'", "'")
    sys.exit(f"no locale key {key}")


EXAMPLE = label("start.example")  # agent A's landing
OPEN = label("run.done.open")  # agent B's run screen
RENT = label("overview.f.rent")  # the report's assumptions
REPORT_MENU = label("report.nav.main")  # the sidebar
MONEY = label("report.nav.money")
OPEN_MENU = label("report.nav.menu")  # the phone's menu button
CHAT_PLACEHOLDER = label("chat.placeholder")
# Each address and the view it shows (the section element's id).
VIEWS = {
    "market": "location",
    "money": "money",
    "taxes": "taxes",
    "loan": "loan",
    "plan": "plan",
    "ask": "ask",
    "sources": "sources",
}
ALL_VIEWS = {"summary", *VIEWS.values()}


def launch(p):
    for channel in ("chrome", "msedge", "chromium"):
        try:
            return p.chromium.launch(channel=channel)
        except Exception:  # noqa: BLE001 - try the next installed browser
            continue
    sys.exit("no browser available")


def watch(page) -> None:
    page.on("console", lambda m: errors.append(f"{page.url}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"{page.url}: {e}"))
    page.add_init_script(f"localStorage.setItem('lang', '{lang}')")
    # The walk never spends speech credits.
    page.add_init_script("localStorage.setItem('centrix.voice', 'off')")


mixed: set[str] = set()


def one_language(page, where: str) -> None:
    """Every line on screen is in the screen's language (names and quoted pages aside)."""
    for line, hits in on_screen(page, lang):
        if line not in mixed:
            mixed.add(line)
            errors.append(f"{where}: another language ({', '.join(hits[:5])}): {line[:140]}")
            print("  OTHER LANGUAGE", where, hits[:5], line[:140], flush=True)


def business_view(page, business: str) -> dict:
    return page.request.get(f"{base}/api/businesses/{business}").json()


def profit(page, business: str) -> int:
    expected = next(s for s in business_view(page, business)["results"]["model"]["scenarios"] if s["name"] == "expected")
    return expected["profit_after_loan"]


def no_sideways(page, where: str) -> None:
    wide = page.evaluate("document.documentElement.scrollWidth")
    print(f"phone width on {where}:", wide)
    if wide > 390:
        errors.append(f"sideways scroll on the phone ({where}): {wide}px")


def shown_views(page) -> list[str]:
    """The report views on the page now (one at a time is expected)."""
    return page.evaluate(f"{sorted(ALL_VIEWS)}.filter((id) => document.getElementById(id))")


def set_rent(page, value: int) -> None:
    rent = page.get_by_label(RENT).first
    rent.scroll_into_view_if_needed()
    rent.fill(str(value))
    rent.press("Enter")
    page.wait_for_timeout(2500)


with sync_playwright() as p:
    browser = launch(p)
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    watch(page)

    def shot(name: str, full: bool = False) -> None:
        page.wait_for_timeout(700)
        page.screenshot(path=str(shots / f"walk-{lang}-{name}.png"), full_page=full)
        one_language(page, name)
        print("shot", name, page.url)

    if existing:
        business = existing
        page.goto(f"{base}/b/{business}", wait_until="load")
        page.wait_for_timeout(3000)
        shot("4-report")
    else:
        page.goto(base + "/open", wait_until="load")
        page.wait_for_timeout(1500)
        shot("1-landing")

        page.get_by_role("button", name=EXAMPLE).first.click()
        page.wait_for_url("**/b/*/run", timeout=20_000)
        page.wait_for_timeout(9000)
        shot("2-run-map")
        page.wait_for_timeout(9000)
        shot("2-run-later")

        opener = page.get_by_role("button", name=OPEN).or_(page.get_by_role("link", name=OPEN)).first
        # While the research goes on, what it shows is read every second and a half.
        for _ in range(320):
            if opener.is_visible():
                break
            one_language(page, "run")
            page.wait_for_timeout(1500)
        expect(opener).to_be_visible(timeout=10_000)
        shot("3-run-done")
        opener.click()
        page.wait_for_url(re.compile(r".*/b/[^/]+/?$"), timeout=10_000)
        page.wait_for_timeout(3000)
        shot("4-report")
        business = page.url.rstrip("/").split("/b/")[1].split("/")[0]
    print("business:", business)

    # The overview is the report's first view, alone.
    views = shown_views(page)
    print("overview shows:", views)
    if views != ["summary"]:
        errors.append(f"the overview shows {views}")

    # The sidebar leads to Money; raise the rent by 5 mln and check the profit falls by exactly that.
    page.get_by_role("navigation", name=REPORT_MENU).get_by_role("link", name=MONEY, exact=True).click()
    page.wait_for_url(re.compile(r".*/b/[^/]+/money$"), timeout=10_000)
    page.wait_for_timeout(1500)
    rent_before = business_view(page, business)["inputs"]["assumptions"]["monthly_rent"]
    before = profit(page, business)
    set_rent(page, rent_before + 5_000_000)
    after = profit(page, business)
    print(f"expected profit after the loan, rent {rent_before:,} -> {rent_before + 5_000_000:,}: {before:,} -> {after:,}")
    if after != before - 5_000_000:
        errors.append(f"profit did not fall by the rent rise: {before} -> {after}")
    shot("5-rent-up")
    if existing:
        set_rent(page, rent_before)  # leave the report as it was
        if profit(page, business) != before:
            errors.append("the rent did not go back")

    # Each address opens its view alone, at the top of the page.
    for name, view in VIEWS.items():
        page.goto(f"{base}/b/{business}/{name}", wait_until="load")
        top = None
        for _ in range(20):
            page.wait_for_timeout(500)
            top = page.evaluate(f"document.getElementById('{view}')?.getBoundingClientRect().top ?? null")
            if top is not None and -40 <= top <= 240:
                break
        views = shown_views(page)
        print(f"/{name}: #{view} top at {top}, views on the page: {views}")
        if top is None or not -40 <= top <= 240:
            errors.append(f"/{name} did not open at #{view} (top {top})")
        if views != [view]:
            errors.append(f"/{name} shows {views}, not only #{view}")
        shot(f"6-{name}")

    # Ask Centrix from the docked bar: the conversation opens at /ask with the question in it.
    page.goto(f"{base}/b/{business}", wait_until="load")
    page.wait_for_timeout(2500)
    ask = page.locator("input[placeholder]").last
    ask.fill("15 mln?")
    ask.press("Enter")
    try:
        page.wait_for_url(re.compile(r".*/b/[^/]+/ask$"), timeout=10_000)
    except Exception:  # noqa: BLE001 - reported below
        errors.append(f"the Ask Centrix bar did not open the conversation ({page.url})")
    page.wait_for_timeout(2500)
    if not page.get_by_placeholder(CHAT_PLACEHOLDER).first.is_visible():
        errors.append("the conversation's input is not on screen")
    shot("7-chat")

    response = page.request.get(f"{base}/api/businesses/{business}/plan.pdf?lang={lang}", timeout=90_000)
    print("pdf:", response.status, response.headers.get("content-type"), len(response.body()), "bytes")
    if response.status != 200 or not response.body().startswith(b"%PDF"):
        errors.append(f"pdf: {response.status}")

    # Phone: the landing and the report, with no sideways scroll; the drawer leads to Money.
    phone = browser.new_page(viewport={"width": 390, "height": 844})
    watch(phone)
    phone.goto(base, wait_until="load")
    phone.wait_for_timeout(1500)
    phone.screenshot(path=str(shots / f"walk-{lang}-8-phone-landing.png"))
    no_sideways(phone, "landing")
    phone.goto(f"{base}/b/{business}", wait_until="load")
    phone.wait_for_timeout(3500)
    phone.screenshot(path=str(shots / f"walk-{lang}-8-phone-report.png"))
    no_sideways(phone, "report")
    try:
        expect(phone.locator("input[placeholder]").last).to_be_visible(timeout=15_000)
    except AssertionError:
        errors.append("the Ask Centrix bar is not on screen on the phone")
    phone.get_by_role("button", name=OPEN_MENU).click()
    phone.wait_for_timeout(800)
    phone.screenshot(path=str(shots / f"walk-{lang}-8-phone-drawer.png"))
    phone.get_by_role("dialog").get_by_role("link", name=MONEY, exact=True).click()
    try:
        phone.wait_for_url(re.compile(r".*/b/[^/]+/money$"), timeout=10_000)
    except Exception:  # noqa: BLE001 - reported below
        errors.append(f"the phone drawer did not lead to Money ({phone.url})")
    phone.wait_for_timeout(1500)
    if phone.get_by_role("dialog").count() and phone.get_by_role("dialog").first.is_visible():
        errors.append("the phone drawer stayed open after picking a view")
    phone.screenshot(path=str(shots / f"walk-{lang}-8-phone-money.png"))
    no_sideways(phone, "money")
    phone.goto(f"{base}/b/{business}/plan", wait_until="load")
    phone.wait_for_timeout(3000)
    phone.screenshot(path=str(shots / f"walk-{lang}-8-phone-plan.png"))
    no_sideways(phone, "plan")

    browser.close()

print(f"{len(errors)} problems")
for error in errors[:15]:
    print("ERR", error[:300])
sys.exit(1 if errors else 0)
