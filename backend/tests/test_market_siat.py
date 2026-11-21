"""SIAT market snapshot: parsing, cache and place lookup, all without the network."""

import json
import os
import time
from pathlib import Path

import httpx
import pytest

from app.market import siat

FIXTURES = Path(__file__).parent / "fixtures" / "siat"
CHILONZOR = ("1726", "1726294")


def fake_fetch(calls: list[str]):
    """Stand-in for siat._fetch_json that serves the trimmed fixture files."""

    def fetch(url: str, params=None, timeout=None):
        calls.append(url)
        if url.endswith("/table/download/"):
            indicator_id = url.rstrip("/").split("/")[-3]
            return {"file_2": f"https://files.test/{indicator_id}.json"}
        name = url.rsplit("/", 1)[-1]
        return json.loads((FIXTURES / name).read_text(encoding="utf-8"))

    return fetch


def offline(url: str, params=None, timeout=None):
    raise httpx.ConnectError("no network in tests")


@pytest.fixture
def cache_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(siat, "CACHE_DIR", tmp_path)
    return tmp_path


def copy_fixtures_to(cache: Path, age_days: float = 0) -> None:
    for f in FIXTURES.glob("*.json"):
        target = cache / f.name
        target.write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
        old = time.time() - age_days * 24 * 3600
        os.utime(target, (old, old))


# ---------------------------------------------------------------- parsing


def test_parse_rows_and_latest_period():
    raw = {
        "data": [
            {
                "klass_id": "1726294",
                "values": [
                    {"year": "2025", "value": 20.0},
                    {"year": "2023", "value": 10.0},
                    {"year": "2026", "value": None},  # empty values are skipped
                    {"year": "2024", "value": "15.5"},
                ],
            },
            {
                "klass_id": "1726",
                "values": [{"year": "2026-Q3", "value": 3}, {"year": "2026-Q1", "value": 1}],
            },
            {"klass_id": "1703", "values": []},
        ]
    }
    rows = siat.parse_rows(raw)
    assert set(rows) == {"1726294", "1726"}
    assert rows["1726294"] == [("2023", 10.0), ("2024", 15.5), ("2025", 20.0)]
    assert siat.latest(rows["1726294"]) == {
        "value": 20.0,
        "period": "2025",
        "previous": {"value": 15.5, "period": "2024"},
    }
    assert siat.latest(rows["1726"])["period"] == "2026-Q3"
    assert siat.latest([("2025", 1.0)])["previous"] is None


def test_snapshot_for_chilonzor(cache_dir, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(siat, "_fetch_json", fake_fetch(calls))
    snap = siat.market_snapshot(*CHILONZOR)

    assert snap["region"] == {"code": "1726", "name": "Toshkent shahri"}
    assert snap["district"] == {"code": "1726294", "name": "Chilonzor tumani"}
    assert snap["missing"] == []
    by_key = {i["key"]: i for i in snap["indicators"]}
    assert list(by_key) == ["population", "wages", "retail", "catering", "businesses"]
    assert all(i["level"] == "district" for i in snap["indicators"])

    pop = by_key["population"]
    assert (pop["value"], pop["period"], pop["unit"]) == (263.7, "2026", "ming kishi")
    assert pop["previous"] == {"value": 265.0, "period": "2025"}
    assert pop["indicator_id"] == 246
    assert pop["source_url"] == "https://siat.stat.uz/reports-filed/246/table-data"
    assert by_key["wages"]["value"] == 7282875.8 and by_key["wages"]["period"] == "2025"
    assert by_key["businesses"]["value"] == 11043.0

    # The second call is served from the cache.
    n = len(calls)
    siat.market_snapshot(*CHILONZOR, lang="ru")
    assert len(calls) == n
    assert {f.name for f in cache_dir.glob("*.json")} == {f.name for f in FIXTURES.glob("*.json")}


def test_snapshot_in_russian_and_region_only(cache_dir, monkeypatch):
    copy_fixtures_to(cache_dir)
    monkeypatch.setattr(siat, "_fetch_json", offline)
    snap = siat.market_snapshot("1726", None, lang="ru")
    assert snap["district"] is None
    assert snap["region"]["name"] == "город Ташкент"
    pop = snap["indicators"][0]
    assert pop["label"] == "Численность постоянного населения"
    assert pop["level"] == "region" and pop["value"] == 3222.3


def test_district_without_data_falls_back_to_region(cache_dir, monkeypatch):
    copy_fixtures_to(cache_dir)
    path = cache_dir / "2704.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    raw["data"] = [r for r in raw["data"] if r["klass_id"] != "1726294"]
    path.write_text(json.dumps(raw), encoding="utf-8")
    monkeypatch.setattr(siat, "_fetch_json", offline)

    retail = siat.market_snapshot(*CHILONZOR)["indicators"][2]
    assert retail["key"] == "retail"
    assert retail["level"] == "region"
    assert retail["value"] == 133489.4  # Tashkent city, 2025


def test_unknown_codes_raise():
    with pytest.raises(ValueError):
        siat.market_snapshot("9999", None)
    with pytest.raises(ValueError):
        siat.market_snapshot("1703", "1726294")  # Chilonzor is not in Andijan region


# ---------------------------------------------------------------- cache and network


def test_stale_cache_is_used_when_network_fails(cache_dir, monkeypatch):
    copy_fixtures_to(cache_dir, age_days=30)
    monkeypatch.setattr(siat, "_fetch_json", offline)
    snap = siat.market_snapshot(*CHILONZOR)
    assert snap["missing"] == []
    assert all(i["stale"] for i in snap["indicators"])
    assert snap["indicators"][0]["value"] == 263.7


def test_stale_cache_is_refreshed_when_network_works(cache_dir, monkeypatch):
    copy_fixtures_to(cache_dir, age_days=30)
    calls: list[str] = []
    monkeypatch.setattr(siat, "_fetch_json", fake_fetch(calls))
    snap = siat.market_snapshot(*CHILONZOR)
    assert len(calls) == 10  # pointer + export for each of the five indicators
    assert not any(i["stale"] for i in snap["indicators"])


def test_no_network_and_no_cache_gives_missing(cache_dir, monkeypatch):
    calls: list[str] = []

    def failing(url, params=None, timeout=None):
        calls.append(url)
        raise httpx.ConnectTimeout("timed out")

    monkeypatch.setattr(siat, "_fetch_json", failing)
    snap = siat.market_snapshot(*CHILONZOR)
    assert snap["indicators"] == []
    assert snap["missing"] == ["population", "wages", "retail", "catering", "businesses"]
    assert snap["fetched_at"] is None
    assert len(calls) == 1  # after the first failure the network is not tried again


def test_bad_export_does_not_overwrite_cache(cache_dir, monkeypatch):
    copy_fixtures_to(cache_dir, age_days=30)
    monkeypatch.setattr(siat, "_fetch_json", lambda url, params=None, timeout=None: {"x": 1})
    raw, info = siat.load_indicator(246)
    assert info["stale"] and raw["data"]
    assert json.loads((cache_dir / "246.json").read_text(encoding="utf-8"))["data"]


# ---------------------------------------------------------------- places


def test_list_places_has_regions_and_districts():
    places = siat.list_places()
    assert len(places) == 14
    tashkent = next(r for r in places if r["code"] == "1726")
    assert tashkent["name_ru"] == "город Ташкент"
    chilonzor = next(d for d in tashkent["districts"] if d["code"] == "1726294")
    assert chilonzor["name_uz"] == "Chilonzor tumani"
    assert chilonzor["name_ru"] == "Чиланзарский район"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Chilonzor", CHILONZOR),
        ("Chilonzor tumani", CHILONZOR),
        ("chilonzor  TUMANI", CHILONZOR),
        ("Чиланзарский район", CHILONZOR),
        ("Чилонзор тумани", CHILONZOR),
        ("Chilanzar district", CHILONZOR),
        ("Toshkent shahri", ("1726", None)),
        ("город Ташкент", ("1726", None)),
        ("Toshkent", ("1726", None)),
        ("Toshkent viloyati", ("1727", None)),
        ("Mirzo Ulug'bek tumani", ("1726", "1726269")),
        ("Andijon shahri", ("1703", "1703401")),
        ("Andijon tumani", ("1703", "1703203")),
        ("Andijon", ("1703", None)),
        ("Farg‘ona", ("1730", None)),
    ],
)
def test_find_place(text, expected):
    assert siat.find_place(text) == expected


def test_find_place_no_match():
    assert siat.find_place("Paris") is None
    assert siat.find_place("") is None
    assert siat.find_place("tumani") is None
