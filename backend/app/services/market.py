"""Official district statistics for a business, with every figure tied to its source."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Business, Fact
from app.lang import LANGS
from app.market import find_place, market_snapshot
from app.services import plans

# Statistics are published in thousands or billions; the full figure is kept beside them
# so that text may quote either "263,7 ming" ("263.7 thousand") or the number written out.
_SCALE = {
    "ming": 1e3, "тыс": 1e3, "thousand": 1e3,
    "mln": 1e6, "млн": 1e6,
    "mlrd": 1e9, "млрд": 1e9, "bn": 1e9,
}  # fmt: skip


def place_codes(business: Business) -> tuple[str, str | None] | None:
    """Region and district codes for the place the owner named, if we recognise it."""
    for text in (business.district, business.region):
        if text and (found := find_place(text)):
            return found
    return None


def snapshot(business: Business, lang: str | None = None) -> dict:
    """Population, wages, retail and catering turnover and business count for the district."""
    lang = lang if lang in LANGS else business.language
    codes = place_codes(business)
    if codes is None:
        return {"available": False, "indicators": [], "missing": []}
    result = market_snapshot(codes[0], codes[1], lang)
    for indicator in result["indicators"]:
        unit = indicator["unit"]
        scale = next((m for word, m in _SCALE.items() if unit.startswith(word)), 1)
        indicator["value_full"] = indicator["value"] * scale
        # The unit that goes with the full figure: "ming kishi" -> "kishi", "bn UZS" -> "UZS".
        indicator["unit_full"] = unit.split(" ", 1)[1] if scale != 1 and " " in unit else unit
    return {"available": bool(result["indicators"]), **result}


def record_snapshot(db: Session, business: Business, result: dict) -> None:
    """Keep the figures as sourced facts, so the plan lists them and text may quote them."""
    known = set(db.scalars(select(Fact.label).where(Fact.business_id == business.id)))
    for indicator in result["indicators"]:
        place = result["district"] if indicator["level"] == "district" else result["region"]
        label = f"{indicator['label']}, {place['name']}, {indicator['period']}"
        if label in known:
            continue
        plans.record_fact(
            db,
            business,
            label=label,
            value=indicator["value_full"],
            unit=indicator["unit_full"],
            source_url=indicator["source_url"],
            source_title=indicator["source_title"],
        )
