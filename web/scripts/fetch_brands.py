"""Fetch the logos of well-known merchants into web/public/brands/<key>.png (128 px).

Run once, from backend/ (it needs Pillow):  uv run python ../web/scripts/fetch_brands.py [key ...]

Each logo is the company's own site icon: its apple-touch-icon when there is one, else the
largest icon its home page links, else the icon a favicon service has for the domain. A few
companies whose sites give none use the icon of their own app (APPS). The keys
are the ones web/src/lib/brands.ts matches merchant names to.
"""

from __future__ import annotations

import io
import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin

from PIL import Image

OUT = Path(__file__).resolve().parents[1] / "public" / "brands"
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
SIZE = 128

BRANDS: dict[str, str] = {
    # taxi, delivery, shops
    "yandex-go": "go.yandex",
    "yandex-eats": "eda.yandex.ru",
    "yandex-plus": "plus.yandex.ru",
    "yandex": "yandex.com",
    "mytaxi": "mytaxi.uz",
    "express24": "express24.uz",
    "uzum": "uzum.uz",
    "wildberries": "wildberries.ru",
    "ozon": "ozon.ru",
    "aliexpress": "aliexpress.com",
    "amazon": "amazon.com",
    "korzinka": "korzinka.uz",
    "makro": "makromarket.uz",
    "havas": "havasfood.uz",
    "carrefour": "carrefour.com",
    "texnomart": "texnomart.uz",
    "mediapark": "mediapark.uz",
    # food
    "evos": "evos.uz",
    "safia": "safiabakery.uz",
    "oqtepa": "oqtepalavash.uz",
    "kfc": "kfc.com",
    "lesailes": "lesailes.uz",
    "feedup": "feedup.uz",
    "bellissimo": "bellissimo.uz",
    # payments, banks
    "payme": "payme.uz",
    "click": "click.uz",
    "uzcard": "uzcard.uz",
    "alif": "alif.uz",
    "kapitalbank": "kapitalbank.uz",
    "tbc": "tbcbank.uz",
    "hamkorbank": "hamkorbank.uz",
    "davrbank": "davrbank.uz",
    # mobile, internet, tv
    "beeline": "beeline.uz",
    "ucell": "ucell.uz",
    "uztelecom": "uztelecom.uz",
    "humans": "humans.uz",
    "itv": "itv.uz",
    # the official sites the review reads
    "cbu": "cbu.uz",
    "soliq": "soliq.uz",
    "stat": "stat.uz",
    "bankuz": "bank.uz",
    "mygov": "my.gov.uz",
    # subscriptions and the world's usual names
    "netflix": "netflix.com",
    "spotify": "spotify.com",
    "youtube": "youtube.com",
    "telegram": "telegram.org",
    "instagram": "instagram.com",
    "facebook": "facebook.com",
    "tiktok": "tiktok.com",
    "google": "google.com",
    "apple": "apple.com",
    "microsoft": "microsoft.com",
    "openai": "openai.com",
    "steam": "steampowered.com",
    "playstation": "playstation.com",
    "booking": "booking.com",
    "airbnb": "airbnb.com",
    "uzairways": "uzairways.com",
}


# Companies whose sites give no usable icon: the icon of their own app instead, found in the
# App Store's public search by name and checked against who published it.
APPS: dict[str, tuple[str, str]] = {
    "nbu": ("Milliy NBU", "National Bank for Foreign Economic Activity"),
    "anorbank": ("Anorbank", "ANOR BANK"),
    "ipakyuli": ("Ipak Yuli Mobile", "IPAK YOLI"),
    "humo": ("HUMO", "HUMO PAY"),
    "mobiuz": ("Mobiuz", "Universal Mobile Systems"),
    "maxway": ("MaxWay", "DELEVER"),
}


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "link":
            return
        a = {k: (v or "") for k, v in attrs}
        rel = a.get("rel", "").lower()
        href = a.get("href", "")
        if "icon" not in rel or not href or href.lower().split("?")[0].endswith(".svg"):
            return
        m = re.search(r"(\d+)x\d+", a.get("sizes", ""))
        size = int(m.group(1)) if m else (180 if "apple" in rel else 32)
        self.found.append((size, href))


def get(url: str, limit: int = 3_000_000) -> bytes | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "*/*"})
        with urllib.request.urlopen(req, timeout=12) as res:
            return res.read(limit)
    except (OSError, ValueError):  # unreachable, refused, not found: this source has nothing
        return None


def picture(data: bytes | None) -> Image.Image | None:
    if not data:
        return None
    try:
        img = Image.open(io.BytesIO(data))
        if getattr(img, "n_frames", 1) > 1:  # an .ico: take its largest frame
            best = max(range(img.n_frames), key=lambda i: (img.seek(i), img.size[0])[1])
            img.seek(best)
        return img.convert("RGBA")
    except (OSError, ValueError, SyntaxError):  # not a picture Pillow can read
        return None


def candidates(domain: str):
    base = f"https://{domain}/"
    yield "touch", get(urljoin(base, "/apple-touch-icon.png"))
    html = get(base, 600_000)
    if html:
        parser = Links()
        parser.feed(html.decode("utf-8", "ignore"))
        for _, href in sorted(parser.found, reverse=True)[:3]:
            yield "page", get(urljoin(base, href))
    yield "service", get(f"https://www.google.com/s2/favicons?domain={domain}&sz=128")
    yield "service", get(f"https://icons.duckduckgo.com/ip3/{domain}.ico")


def app_icon(term: str, seller: str) -> bytes | None:
    query = urlencode({"term": term, "entity": "software", "country": "uz", "limit": 5})
    found = get(f"https://itunes.apple.com/search?{query}")
    if not found:
        return None
    for app in json.loads(found).get("results", []):
        if seller.lower() in app.get("sellerName", "").lower() and app.get("artworkUrl512"):
            return get(app["artworkUrl512"])
    return None


def fetch(key: str, domain: str) -> str:
    best: tuple[int, str, Image.Image] | None = None
    found = [("app", app_icon(*APPS[key]))] if key in APPS else candidates(domain)
    for source, data in found:
        img = picture(data)
        if img is None:
            continue
        side = min(img.size)
        if best is None or side > best[0]:
            best = (side, source, img)
        if side >= 96:
            break
    if best is None or best[0] < 32:
        return f"{key}: nothing usable"
    side, source, img = best
    w, h = img.size
    edge = max(w, h)
    square = Image.new("RGBA", (edge, edge), (255, 255, 255, 0))
    square.paste(img, ((edge - w) // 2, (edge - h) // 2))
    square.resize((SIZE, SIZE), Image.LANCZOS).save(OUT / f"{key}.png", optimize=True)
    return f"{key}: {side}px from {source}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    wanted = sys.argv[1:] or [*BRANDS, *APPS]
    for key in wanted:
        print(fetch(key, BRANDS.get(key, "")), flush=True)


if __name__ == "__main__":
    main()
