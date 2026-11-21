"""Screenshots of the research screen at several moments of one fresh run.

Usage: uv run --project ../backend python scripts/theatre_shots.py <prefix> [width] [height]
       [--lang ru] [--times 1500,5000,9000] [--base http://localhost:5182]
       [--api http://127.0.0.1:8052] [--point 41.2756,69.2034 | --no-point]
       [--district "Chilonzor tumani"] [--region "Toshkent shahri"] [--reduced] [--business ID]
Prints console errors and any request that left the page's own origin.
"""

import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

flags = sys.argv[1:]
VALUED = {"--lang", "--times", "--base", "--api", "--point", "--district", "--region", "--business"}
args = [a for i, a in enumerate(flags) if not a.startswith("--") and (i == 0 or flags[i - 1] not in VALUED)]
prefix = args[0]
width = int(args[1]) if len(args) > 1 else 1440
height = int(args[2]) if len(args) > 2 else 900


def flag(key, default=None):
    return flags[flags.index(key) + 1] if key in flags else default


base = flag("--base", "http://localhost:5182").rstrip("/")
api = flag("--api", "http://127.0.0.1:8052").rstrip("/") + "/api"
lang = flag("--lang", "uz")
times = [int(x) for x in flag("--times", "1500,4500,8000,12000,18000,26000,34000").split(",")]

payload = {
    "business_type": "cafe",
    "description": "Kafe",
    "region": flag("--region", "Toshkent shahri"),
    "district": flag("--district", "Chilonzor tumani"),
    "legal_form": "mchj",
    "own_funds": 150_000_000,
    "loan_amount": 200_000_000,
    "collateral_value": 250_000_000,
    "language": lang,
}
with httpx.Client(timeout=60) as c:
    bid = flag("--business")
    if not bid:
        bid = c.post(f"{api}/businesses", json=payload).json()["business"]["id"]
        if "--no-point" not in flags:
            lat, lon = (float(v) for v in flag("--point", "41.2756,69.2034").split(","))
            c.put(f"{api}/businesses/{bid}/site/point", json={"lat": lat, "lon": lon}).raise_for_status()
        c.post(f"{api}/businesses/{bid}/runs", json={"lang": lang}).raise_for_status()
print("business", bid)

out = Path(__file__).resolve().parent.parent / ".shots"
with sync_playwright() as p:
    browser = None
    for channel in ("chromium", "msedge", "chrome"):
        try:
            browser = p.chromium.launch(channel=channel)
            break
        except Exception:  # noqa: BLE001 - try the next installed browser
            continue
    if browser is None:
        sys.exit("no browser available")
    context = browser.new_context(
        viewport={"width": width, "height": height},
        reduced_motion="reduce" if "--reduced" in flags else "no-preference",
    )
    page = context.new_page()
    errors, outside = [], []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda r: outside.append(r.url) if not r.url.startswith((base, "data:", "blob:")) else None)
    page.add_init_script(f"localStorage.setItem('lang', '{lang}')")
    began = time.monotonic()
    page.goto(f"{base}/b/{bid}/run", wait_until="load")
    for at in times:
        wait = at / 1000 - (time.monotonic() - began)
        if wait > 0:
            page.wait_for_timeout(int(wait * 1000))
        path = out / f"{prefix}-{at:05d}.png"
        page.screenshot(path=str(path))
        print(path.name)
    for e in errors[:10]:
        print("ERR", e[:300])
    print("outside requests:", len(outside))
    for u in outside[:10]:
        print("OUT", u[:200])
    browser.close()
