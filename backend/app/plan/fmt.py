"""Number formatting for the plan: spaced thousands, a decimal comma (a point in English)."""

from __future__ import annotations

import re
from datetime import date, timedelta

from app.lang import normal
from app.plan.i18n import MONTHS, tr

NBSP = chr(160)  # no-break space: keeps a number and its unit on one line


def decimal_mark(lang: str | None = "uz") -> str:
    """',' in Uzbek and Russian, '.' in English."""
    return "." if lang == "en" else ","


def number(value: float, decimals: int = 0, lang: str | None = "uz") -> str:
    """1296000 -> '1 296 000'; 42.7 -> '42,7' (uz, ru) or '42.7' (en)."""
    text = f"{value:,.{decimals}f}"
    return text.replace(",", NBSP).replace(".", decimal_mark(lang))


def money(value: float, lang: str) -> str:
    return f"{number(round(value), 0, lang)}{NBSP}{tr(lang, 'unit.uzs')}"


def percent(fraction: float, decimals: int = 0, lang: str | None = "uz") -> str:
    """0.24 -> '24%'; 0.429 with one decimal -> '42,9%' ('42.9%' in English)."""
    return f"{number(fraction * 100, decimals, lang)}%"


def rate(fraction: float, lang: str | None = "uz") -> str:
    """Interest and tax rates: whole percent when exact, otherwise two decimals."""
    pct = fraction * 100
    return percent(fraction, 0 if abs(pct - round(pct)) < 1e-9 else 2, lang)


def count(value: float, lang: str | None = "uz") -> str:
    """Customers a day and similar: no decimals when whole."""
    return number(value, 0 if float(value).is_integer() else 1, lang)


def day_of_year(day: int, year: int, lang: str) -> str:
    """Day number within a year as '9-oktabr' / '9 октября' / '9 October'."""
    d = date(year, 1, 1) + timedelta(days=day - 1)
    lang = normal(lang)
    month = MONTHS[lang][d.month - 1]
    return f"{d.day}-{month}" if lang == "uz" else f"{d.day} {month}"


def long_date(iso: str, lang: str) -> str:
    """'2026-11-18' -> '2026-yil 18-noyabr' / '18 ноября 2026 г.' / '18 November 2026'."""
    y, m, d = (int(part) for part in iso[:10].split("-"))
    lang = normal(lang)
    month = MONTHS[lang][m - 1]
    if lang == "ru":
        return f"{d} {month} {y} г."
    if lang == "en":
        return f"{d} {month} {y}"
    return f"{y}-yil {d}-{month}"


def short_date(iso: str, lang: str | None = "uz") -> str:
    """'2026-11-17' -> '17.11.2026'; in English '17 November 2026' (no day-month order to guess)."""
    if lang == "en":
        return long_date(iso, "en")
    y, m, d = iso[:10].split("-")
    return f"{d}.{m}.{y}"


_GAPS = re.compile(r"[ \t\r\n]+")
_GROUPS = re.compile(r"(?<=\d) (?=\d{3}(?!\d))")
_UNITS = re.compile(r"(?<=\d) (?=(?:UZS|so'm|сум)\b)")


def tidy(value) -> str:
    """One line of text someone else wrote (a model, a person), with its figures kept
    together the way ours are: "2 100 000 UZS" does not break across lines."""
    text = _GAPS.sub(" ", str(value or "")).strip()
    return _UNITS.sub(chr(160), _GROUPS.sub(chr(160), text))
