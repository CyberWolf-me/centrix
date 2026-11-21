"""Take a screenshot of a page of the running web app, for reviewing the design.

Usage: uv run --project ../backend python scripts/shot.py <path> <name> [width] [height] [--full]
       [--click "text"] [--wait ms] [--lang ru] [--base http://localhost:5174]
       [--requests]   (also list every request that left the page's own origin)
       [--until load]  (when a live stream keeps the network busy)
"""

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

flags = sys.argv[1:]
VALUED = {"--click", "--wait", "--lang", "--after", "--base", "--until"}
args = [
    a
    for i, a in enumerate(flags)
    if not a.startswith("--") and (i == 0 or flags[i - 1] not in VALUED)
]
path, name = args[0], args[1]
width = int(args[2]) if len(args) > 2 else 1440
height = int(args[3]) if len(args) > 3 else 900


def flag(key: str) -> str | None:
    return flags[flags.index(key) + 1] if key in flags else None


out = Path(__file__).resolve().parent.parent / ".shots" / f"{name}.png"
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
    page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=1)
    errors = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    if flag("--lang"):
        page.add_init_script(f"localStorage.setItem('lang', '{flag('--lang')}')")
    base = (flag("--base") or "http://localhost:5173").rstrip("/")
    outside = []
    page.on(
        "request",
        lambda r: outside.append(r.url) if not r.url.startswith((base, "data:", "blob:")) else None,
    )
    page.goto(f"{base}{path}", wait_until=flag("--until") or "networkidle")
    page.wait_for_timeout(int(flag("--wait") or 1200))
    if flag("--click"):
        page.get_by_text(flag("--click"), exact=False).first.click()
        page.wait_for_timeout(int(flag("--after") or 1500))
    page.screenshot(path=str(out), full_page="--full" in flags)
    print(out, page.url)
    for e in errors[:8]:
        print("ERR", e[:300])
    if "--requests" in flags:
        print(f"requests outside {base}: {len(outside)}")
        for url in outside[:20]:
            print("OUT", url[:200])
    browser.close()
