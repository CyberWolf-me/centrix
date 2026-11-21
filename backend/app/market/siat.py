"""District statistics from SIAT (siat.stat.uz), the open data portal of the Statistics Agency.

How the data is fetched:
- `GET /api/sdmx/{id}/table/download/` returns a small JSON with `file_2`: a link to a full JSON
  export of the indicator, one row per region and district (`klass_id` is the SOATO code,
  `values` is a list of `{"year": ..., "value": ...}`).
- That export is cached as `data/siat/{id}.json` and refreshed after 7 days. If the network
  fails we use the old file; if there is no file the indicator is reported as missing.

Places (regions and districts with names in four scripts) live in `places_uz.json`, generated
from `GET /api/sdmx/246/table/?classifier_item={region row id}` by `scripts/fetch_siat.py`.
Codes are SOATO: 4 digits for a region (1726 = Tashkent city), 7 for a district or city
inside it (1726294 = Chilonzor district).
"""

from __future__ import annotations

import difflib
import json
import os
import re
import time
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import httpx

from app.config import DATA_DIR
from app.lang import normal

API_BASE = "https://siat.stat.uz/api/sdmx"
PAGE_BASE = "https://siat.stat.uz/reports-filed"
USER_AGENT = "centrix/0.1"
TIMEOUT_S = 10.0
CACHE_TTL_S = 7 * 24 * 3600
CACHE_DIR = DATA_DIR / "siat"
PLACES_FILE = Path(__file__).with_name("places_uz.json")
COUNTRY_CODE = "1700"

SOURCE_TITLE = {
    "uz": "siat.stat.uz — Statistika agentligi",
    "ru": "siat.stat.uz — Агентство статистики",
    "en": "siat.stat.uz — Statistics Agency",
}

# The five indicators of the snapshot. Labels and units follow each indicator's
# SIAT metadata (`/api/sdmx/{id}/metadata/`). Values are kept in the source unit.
INDICATORS: list[dict[str, Any]] = [
    {
        "key": "population",
        "id": 246,
        "code": "2.01.02.0001",
        "label": {
            "uz": "Doimiy aholi soni",
            "ru": "Численность постоянного населения",
            "en": "Resident population",
        },
        "unit": {"uz": "ming kishi", "ru": "тыс. человек", "en": "thousand people"},
        "period_note": {
            "uz": "yil boshiga",
            "ru": "на начало года",
            "en": "at the start of the year",
        },
    },
    {
        "key": "wages",
        "id": 500,
        "code": "2.02.02.1300",
        "label": {
            "uz": "O‘rtacha oylik nominal ish haqi",
            "ru": "Среднемесячная номинальная начисленная заработная плата",
            "en": "Average monthly nominal wage",
        },
        "unit": {"uz": "so‘m", "ru": "сум", "en": "UZS"},
        "period_note": {
            "uz": "yil bo‘yicha o‘rtacha",
            "ru": "в среднем за год",
            "en": "average for the year",
        },
    },
    {
        "key": "retail",
        "id": 2704,
        "code": "1.07.02.0001",
        "label": {
            "uz": "Chakana savdo hajmi",
            "ru": "Объём розничной торговли",
            "en": "Retail trade turnover",
        },
        "unit": {"uz": "mlrd. so‘m", "ru": "млрд. сум", "en": "bn UZS"},
        "period_note": {"uz": "yil davomida", "ru": "за год", "en": "for the year"},
    },
    {
        "key": "catering",
        "id": 4462,
        "code": "1.05.01.0133",
        "label": {
            "uz": "Yashash va ovqatlanish xizmatlari hajmi",
            "ru": "Объём услуг по проживанию и питанию",
            "en": "Accommodation and food services",
        },
        "unit": {"uz": "mlrd. so‘m", "ru": "млрд. сум", "en": "bn UZS"},
        "period_note": {"uz": "yil davomida", "ru": "за год", "en": "for the year"},
    },
    {
        "key": "businesses",
        "id": 2044,
        "code": "1.09.01.0040",
        "label": {
            "uz": "Faoliyat ko‘rsatayotgan tadbirkorlik subyektlari soni",
            "ru": "Количество действующих субъектов предпринимательства",
            "en": "Number of active businesses",
        },
        "unit": {"uz": "ta", "ru": "ед.", "en": "units"},
        "period_note": {
            "uz": "1 yanvar holatiga, dehqon va fermer xo‘jaliklarisiz",
            "ru": "на 1 января, без дехканских и фермерских хозяйств",
            "en": "as of 1 January, excluding dehkan and private farms",
        },
    },
]


# ---------------------------------------------------------------- network and cache


def _fetch_json(url: str, params: dict | None = None, timeout: float = TIMEOUT_S) -> Any:
    """GET a URL and parse JSON. The only function that touches the network."""
    with httpx.Client(
        timeout=timeout, headers={"User-Agent": USER_AGENT}, follow_redirects=True
    ) as client:
        resp = client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


def _download_indicator(indicator_id: int) -> dict:
    """Fetch the full export of one indicator (all regions and districts)."""
    pointer = _fetch_json(f"{API_BASE}/{indicator_id}/table/download/")
    data = _fetch_json(pointer["file_2"])
    if not isinstance(data, dict) or not isinstance(data.get("data"), list) or not data["data"]:
        raise ValueError(f"unexpected export format for indicator {indicator_id}")
    return data


def _cache_path(indicator_id: int) -> Path:
    return CACHE_DIR / f"{indicator_id}.json"


def _write_cache(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def load_indicator(
    indicator_id: int, allow_network: bool = True, refresh: bool = False
) -> tuple[dict | None, dict]:
    """Return (raw export, info) for one indicator; never raises because of the network.

    Uses the cache while it is younger than 7 days, unless `refresh` is set.

    `info` has `fetched_at` (ISO time of the cached copy), `stale` (cache older than the TTL
    and could not be refreshed) and `network_error` (text, or None).
    """
    path = _cache_path(indicator_id)
    cached = None
    age = None
    if path.exists():
        try:
            cached = json.loads(path.read_text(encoding="utf-8"))
            age = time.time() - path.stat().st_mtime
        except (OSError, ValueError):
            cached = None

    if cached is not None and not refresh and age is not None and age < CACHE_TTL_S:
        return cached, _info(path, stale=False, error=None)

    error = None
    if allow_network:
        try:
            fresh = _download_indicator(indicator_id)
            _write_cache(path, fresh)
            return fresh, _info(path, stale=False, error=None)
        except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError) as exc:
            error = f"{type(exc).__name__}: {exc}"

    if cached is not None:
        return cached, _info(path, stale=True, error=error)
    return None, {"fetched_at": None, "stale": False, "network_error": error}


def _info(path: Path, stale: bool, error: str | None) -> dict:
    mtime = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
    return {
        "fetched_at": mtime.isoformat(timespec="seconds"),
        "stale": stale,
        "network_error": error,
    }


# ---------------------------------------------------------------- parsing


def _period_key(period: str) -> tuple[int, ...]:
    """Sort key for periods like "2025", "2026-Q3" or "2026-07"."""
    return tuple(int(n) for n in re.findall(r"\d+", period))


def parse_rows(raw: dict) -> dict[str, list[tuple[str, float]]]:
    """Map SOATO code -> [(period, value), ...] sorted oldest first; skips empty values."""
    out: dict[str, list[tuple[str, float]]] = {}
    for row in raw.get("data", []):
        code = str(row.get("klass_id", "")).strip()
        points = []
        for item in row.get("values") or []:
            try:
                value = float(item["value"])
            except (KeyError, TypeError, ValueError):
                continue
            points.append((str(item["year"]), value))
        if code and points:
            out[code] = sorted(points, key=lambda p: _period_key(p[0]))
    return out


def latest(points: list[tuple[str, float]]) -> dict:
    """Latest value with its period, plus the previous one when there is one."""
    period, value = points[-1]
    result: dict[str, Any] = {"value": value, "period": period, "previous": None}
    if len(points) > 1:
        prev_period, prev_value = points[-2]
        result["previous"] = {"value": prev_value, "period": prev_period}
    return result


def _source_updated(raw: dict) -> str | None:
    """Date the agency last changed the indicator (from the export rows)."""
    rows = raw.get("data") or []
    return rows[0].get("change_date") if rows else None


# ---------------------------------------------------------------- places


@lru_cache
def list_places() -> list[dict]:
    """Regions with their districts: codes and names in uz (Latin), ru, en and uzc (Cyrillic)."""
    return json.loads(PLACES_FILE.read_text(encoding="utf-8"))


def _region(code: str) -> dict | None:
    return next((r for r in list_places() if r["code"] == code), None)


def _place_name(place: dict, lang: str) -> str:
    return place.get(f"name_{lang}") or place["name_uz"]


# Look-alike letters: SIAT names sometimes mix Latin and Cyrillic (e.g. "Aндижон" with a
# Latin A, "Улугноpский" with a Latin p). We fix them to the script of the field.
_LATIN_TO_CYR = str.maketrans("AaBCcEeHKMOoPpTXxy", "АаВСсЕеНКМОоРрТХху")
_CYR_TO_LATIN = str.maketrans("АаВСсЕеНКМОоРрТХху", "AaBCcEeHKMOoPpTXxy")


def _clean_name(text: str, cyrillic: bool) -> str:
    text = " ".join(str(text or "").split())
    if cyrillic:
        return text.translate(_LATIN_TO_CYR)
    text = text.translate(_CYR_TO_LATIN)
    return re.sub(r"(?<=[a-z])(city|district)$", r" \1", text)  # "Khanabadcity"


def fetch_places_from_api() -> list[dict]:
    """Build the places list from the population table (used by scripts/fetch_siat.py)."""

    def clean(row: dict) -> dict:
        return {
            "code": str(row["code"]),
            "name_uz": _clean_name(row.get("name_uz"), cyrillic=False),
            "name_ru": _clean_name(row.get("name_ru"), cyrillic=True),
            "name_en": _clean_name(row.get("name_en"), cyrillic=False),
            "name_uzc": _clean_name(row.get("name_uzc"), cyrillic=True),
        }

    regions = []
    for row in _fetch_json(f"{API_BASE}/246/table/", timeout=30):
        if row.get("is_root") or str(row.get("code")) == COUNTRY_CODE:
            continue
        detail = _fetch_json(
            f"{API_BASE}/246/table/", params={"classifier_item": row["id"]}, timeout=30
        )
        children = detail[0].get("children", []) if detail else []
        regions.append({**clean(row), "districts": [clean(c) for c in children]})
    return regions


# Cyrillic (Uzbek and Russian) to Latin, close to the official Uzbek Latin spelling.
_TRANSLIT = str.maketrans(
    {
        "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j",
        "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
        "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "x", "ц": "ts",
        "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "", "ы": "i", "ь": "", "э": "e", "ю": "yu",
        "я": "ya", "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
    }
)  # fmt: skip
_APOSTROPHES = re.compile(r"[‘’ʻʼ`'´]")
_KIND_WORDS = {
    "city": {"shahri", "shahar", "shahr", "gorod", "g", "city"},
    "district": {"tumani", "tuman", "rayon", "rayoni", "district"},
    "region": {"viloyati", "viloyat", "oblast", "region", "respublikasi", "respublika", "republic"},
}
_RU_ADJ = re.compile(r"(skiy|skaya|skoy|skogo|skij)$")  # Russian adjective endings


def _split_name(text: str) -> tuple[str, set[str]]:
    """Loose form of a place name: (core words, kinds such as city/district/region)."""
    text = _APOSTROPHES.sub("", text.lower()).translate(_TRANSLIT)
    words = re.findall(r"[a-z0-9]+", text)
    kinds = {kind for kind, vocab in _KIND_WORDS.items() if vocab & set(words)}
    core = [_RU_ADJ.sub("", w) for w in words if not any(w in v for v in _KIND_WORDS.values())]
    return " ".join(w for w in core if w), kinds


@lru_cache
def _name_index() -> list[tuple[str, set[str], str, str | None]]:
    """(core, kinds, region code, district code or None) for every name of every place."""
    index = []
    for region in list_places():
        places = [(region, region["code"], None)]
        places += [(d, region["code"], d["code"]) for d in region["districts"]]
        for place, region_code, district_code in places:
            for key in ("name_uz", "name_ru", "name_en", "name_uzc"):
                if place.get(key):
                    core, kinds = _split_name(place[key])
                    index.append((core, kinds, region_code, district_code))
    return index


def find_place(text: str) -> tuple[str, str | None] | None:
    """Match a loose place name ("Chilonzor", "Чиланзарский район", "Toshkent shahri").

    Returns (region_code, district_code or None), or None if nothing matches.
    When a name fits several places, a region beats a district and the kind of place
    named in the text (city, district, region) breaks ties.
    """
    core, kinds = _split_name(text or "")
    if not core:
        return None
    index = _name_index()
    hits = [e for e in index if e[0] == core]
    if not hits:
        close = difflib.get_close_matches(core, {e[0] for e in index}, n=1, cutoff=0.8)
        hits = [e for e in index if close and e[0] == close[0]]
    if not hits:
        return None

    def score(entry: tuple[str, set[str], str, str | None]) -> float:
        _, entry_kinds, _, district_code = entry
        s = 0.0 if district_code else 1.0  # prefer a region
        if kinds:
            s += 2.0 if kinds & entry_kinds else 0.0
        elif "city" in entry_kinds and not district_code:
            s += 0.5  # bare "Toshkent" means Tashkent city
        return s

    best = max(hits, key=score)  # max keeps the first of equal scores
    return best[2], best[3]


# ---------------------------------------------------------------- snapshot


def market_snapshot(region_code: str, district_code: str | None, lang: str = "uz") -> dict:
    """Official statistics for a district (or a region), each with its period and source.

    Never raises because of the network: indicators without data go to `missing`.
    Raises ValueError for an unknown region code or a district outside the region.
    """
    lang = normal(lang)
    region = _region(region_code)
    if region is None:
        raise ValueError(f"unknown region code: {region_code}")
    district = None
    if district_code:
        district = next((d for d in region["districts"] if d["code"] == district_code), None)
        if district is None:
            raise ValueError(f"district {district_code} is not in region {region_code}")

    indicators = []
    missing = []
    fetched_times = []
    network_ok = True
    for ind in INDICATORS:
        # After one network failure, do not wait for more timeouts in this call.
        raw, info = load_indicator(ind["id"], allow_network=network_ok)
        if info["network_error"]:
            network_ok = False
        rows = parse_rows(raw) if raw else {}
        if district and district["code"] in rows:
            points, level = rows[district["code"]], "district"
        elif region["code"] in rows:
            points, level = rows[region["code"]], "region"
        else:
            missing.append(ind["key"])
            continue
        fetched_times.append(info["fetched_at"])
        indicators.append(
            {
                "key": ind["key"],
                "label": ind["label"][lang],
                **latest(points),
                "unit": ind["unit"][lang],
                "period_note": ind["period_note"][lang],
                "level": level,
                "indicator_id": ind["id"],
                "indicator_code": ind["code"],
                "source_url": f"{PAGE_BASE}/{ind['id']}/table-data",
                "source_title": SOURCE_TITLE[lang],
                "source_updated": _source_updated(raw),
                "stale": info["stale"],
            }
        )

    return {
        "region": {"code": region["code"], "name": _place_name(region, lang)},
        "district": (
            {"code": district["code"], "name": _place_name(district, lang)} if district else None
        ),
        "indicators": indicators,
        "missing": missing,
        # Time of the oldest cached copy used; None if nothing was available.
        "fetched_at": min(fetched_times) if fetched_times else None,
    }


def place_label(district: str | None, region: str | None, lang: str = "uz") -> str:
    """The place as "district, region" in the asked language.

    When we do not recognise the place, the owner's own words come back unchanged.
    """
    written = ", ".join(p for p in (district, region) if p)
    found = next((hit for text in (district, region) if text and (hit := find_place(text))), None)
    if not found:
        return written
    region_code, district_code = found
    place = _region(region_code)
    if not place:
        return written
    names = [_place_name(place, lang)]
    if district_code:
        inner = next((d for d in place.get("districts", []) if d["code"] == district_code), None)
        if inner:
            names.insert(0, _place_name(inner, lang))
    return ", ".join(names)
