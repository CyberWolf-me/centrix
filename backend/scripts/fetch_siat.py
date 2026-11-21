"""Prefetch SIAT indicators into data/siat/ so the demo works offline.

Usage (from backend/):
    uv run python scripts/fetch_siat.py           # refresh all five indicators
    uv run python scripts/fetch_siat.py --places  # also rebuild app/market/places_uz.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.market import siat


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Uzbek letters on a Windows console
    if "--places" in sys.argv:
        places = siat.fetch_places_from_api()
        text = json.dumps(places, ensure_ascii=False, indent=1)
        siat.PLACES_FILE.write_text(text + "\n", encoding="utf-8")
        siat.list_places.cache_clear()
        siat._name_index.cache_clear()
        n = sum(len(r["districts"]) for r in places)
        print(f"places: {len(places)} regions, {n} districts -> {siat.PLACES_FILE}")

    # Always refresh; on failure the old cache is kept.
    for ind in siat.INDICATORS:
        _, info = siat.load_indicator(ind["id"], refresh=True)
        status = "STALE " + info["network_error"] if info["network_error"] else "ok"
        print(f"fetch {ind['id']:>5} {ind['key']:<11} {status}")

    region, district = siat.find_place("Chilonzor tumani")
    snap = siat.market_snapshot(region, district)
    print(f"\n{snap['district']['name']}, {snap['region']['name']}:")
    for i in snap["indicators"]:
        prev = i["previous"]
        trend = f" (prev {prev['value']:,.1f} in {prev['period']})" if prev else ""
        print(
            f"  {i['indicator_id']:>5} {i['key']:<11} {i['value']:>14,.1f} {i['unit']:<11}"
            f" {i['period']} [{i['level']}]{trend}"
        )
    if snap["missing"]:
        print("  missing:", ", ".join(snap["missing"]))


if __name__ == "__main__":
    main()
