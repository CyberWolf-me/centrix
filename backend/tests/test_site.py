"""The owner's spot on the map: radius search, wording, saving the point, the plan block.

Everything runs on a tiny made-up map around one point in Chilonzor. A last test reads the
real `geo/` files and is skipped when they are not there.
"""

from __future__ import annotations

import gzip
import json
import math
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db
from app.events import events_after
from app.main import create_app
from app.market import places, site
from app.market.places import distance_m
from app.rules import load_benchmarks
from app.services import instant

LAT, LON = 41.2756, 69.2034  # Chilonzor
M_LAT = 1 / 111_195  # degrees of latitude per metre
M_LON = 1 / (111_195 * math.cos(math.radians(LAT)))

# [lat, lon, category, name, name_uz, name_ru, chain, brand, sources bits]
CATEGORIES = ["cafe", "clothing", "coffee_shop", "dessert_shop", "fitness", "grocery"]
ROWS = [
    [LAT + 100 * M_LAT, LON, 0, "Bistro", None, "Бистро", 0, None, 1],
    [LAT, LON + 250 * M_LON, 2, None, None, None, 0, None, 4],
    [LAT - 400 * M_LAT, LON, 3, "Dolce", None, None, 1, "Dolce Freddo", 3],
    [LAT + 800 * M_LAT, LON, 0, "Far Cafe", None, None, 0, None, 1],
    [LAT, LON - 200 * M_LON, 1, "Moda", None, None, 0, None, 2],
    [LAT - 450 * M_LAT, LON, 4, "Gym", None, None, 0, None, 1],
    [LAT + 50 * M_LAT, LON, 5, "Do‘kon", None, None, 0, None, 1],
]
PEOPLE = [
    [LAT, LON, 100.0],
    [LAT + 300 * M_LAT, LON, 200.0],
    [LAT + 700 * M_LAT, LON, 400.0],
]
META = {
    "sources": {
        "osm": {"release": "replication timestamp 2026-10-09T20:21:04Z", "retrieved": "2026-10-10"},
        "overture_places": {"release": "2026-09-23.1", "retrieved": "2026-10-10"},
        "fsq_os_places": {"release": "dt=2026-09-15", "retrieved": "2026-10-10"},
        "worldpop_2026": {"release": "R2025A 2026", "retrieved": "2026-10-10"},
    },
    "population_reference_date": "2026-07-01",
}
D = 0.05  # half the side of the covered square, in degrees


def write_geo(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    area = [[LON - D, LAT - D], [LON + D, LAT - D], [LON + D, LAT + D], [LON - D, LAT + D]]
    data = {
        "categories": CATEGORIES,
        "rows": ROWS,
        "districts": [{"name": "Chilonzor", "soato": "1726294", "lat": 41.28, "lon": 69.21}],
        "city": {"lat": LAT + 0.01, "lon": LON + 0.01},
        "area": [*area, area[0]],
        "bbox": [LON - D, LAT - D, LON + D, LAT + D],
        "meta": META,
    }
    for name, payload in (
        ("places.json.gz", data),
        ("population.json.gz", {"rows": PEOPLE, "meta": META}),
    ):
        with gzip.open(folder / name, "wt", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False)
    (folder / "tashkent.pmtiles").write_bytes(bytes(range(256)) * 4)
    return folder


@pytest.fixture
def geo_dir(tmp_path, monkeypatch):
    folder = write_geo(tmp_path / "geo")
    monkeypatch.setenv("APP_GEO_DIR", str(folder))
    return folder


@pytest.fixture
def geo(geo_dir):
    return places.load()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


CAFE = {
    "business_type": "cafe",
    "region": "Toshkent shahri",
    "district": "Chilonzor tumani",
    "legal_form": "mchj",
}


def new_cafe(client, **extra) -> str:
    response = client.post("/api/businesses", json={**CAFE, **extra})
    assert response.status_code == 201
    return response.json()["business"]["id"]


# ---------------------------------------------------------------- places


def test_distance_is_haversine():
    assert distance_m(LAT, LON, LAT + 1000 * M_LAT, LON) == pytest.approx(1000, abs=1)
    assert distance_m(LAT, LON, LAT, LON + 1000 * M_LON) == pytest.approx(1000, abs=1)


def test_radius_search_is_sorted_and_limited_to_the_categories(geo):
    found = geo.nearby(LAT, LON, 500, ["cafe", "coffee_shop", "dessert_shop"])
    assert [n.place.name for n in found] == ["Bistro", None, "Dolce"]
    assert [round(n.distance_m) for n in found] == [100, 250, 400]
    assert found[2].place.chain and found[2].place.brand == "Dolce Freddo"
    assert found[2].place.sources == ("osm", "overture")
    assert len(geo.nearby(LAT, LON, 1000, ["cafe"])) == 2
    assert geo.nearby(LAT, LON, 80, ["cafe"]) == []


def test_people_within_the_radius(geo):
    assert geo.residents_within(LAT, LON, 250) == 100
    assert geo.residents_within(LAT, LON, 500) == 300
    assert geo.residents_within(LAT, LON, 1000) == 700


def test_covered_area_and_default_points(geo):
    assert geo.covered(LAT, LON)
    assert not geo.covered(LAT + 2 * D, LON)
    assert not geo.covered(39.65, 66.96)  # Samarkand
    assert geo.district_point("1726294") == (41.28, 69.21)
    assert geo.district_point("1726266") is None


def test_missing_files_are_reported(tmp_path):
    with pytest.raises(places.GeoUnavailable):
        places.load(tmp_path / "nothing")


# ---------------------------------------------------------------- wording


def test_counts_are_minimums_and_unnamed_places_are_counted(geo):
    result = site.analyse(geo, "cafe", LAT, LON, 500, "uz")
    rivals = result["competitors"]
    assert rivals["count"] == 3 and rivals["minimum"] is True
    assert rivals["unnamed"] == 1 and rivals["named"] == 2 and rivals["chains"] == 1
    assert "kamida 3 ta" in rivals["headline"]
    assert [i["name"] for i in rivals["items"]] == ["Bistro", None, "Dolce"]
    assert {c["key"]: c["count"] for c in rivals["categories"]} == {
        "cafe": 1,
        "coffee_shop": 1,
        "dessert_shop": 1,
    }
    helpers = result["complements"]
    assert helpers["count"] == 2 and helpers["minimum"] is True
    assert result["residents"] == {
        "count": 300,
        "approximate": True,
        "headline": "500 m ichida taxminan 300 kishi yashaydi",
        "reference_date": "2026-07-01",
    }

    ru = site.analyse(geo, "cafe", LAT, LON, 500, "ru")
    assert "не меньше 3" in ru["competitors"]["headline"]
    assert ru["competitors"]["items"][0]["name"] == "Бистро"  # the Russian name when there is one
    codes = [c["code"] for c in site.caveats(geo, "uz", unnamed=1)]
    assert codes[0] == "minimum" and "unnamed" in codes and "no_verdict" in codes


def test_no_score_or_verdict_in_the_answer(geo):
    text = json.dumps(site.analyse(geo, "cafe", LAT, LON, 500, "uz"), ensure_ascii=False).lower()
    for word in ("score", "rating", "verdict", "good", "bad", "yaxshi joy", "forecast"):
        assert word not in text


def test_people_are_rounded():
    assert site.round_people(12_347) == 12_300
    assert site.round_people(347) == 350


def test_every_business_type_has_categories_with_names():
    for key, spec in load_benchmarks().types.items():
        assert spec.competitors, key
        for category in [*spec.competitors, *spec.complements]:
            assert category in site.CATEGORY_NAMES, category
    competitors, complements = site.business_categories("phone_shop")
    assert "electronics" in competitors and "electronics" not in complements


# ---------------------------------------------------------------- API


def test_no_point_opens_on_the_district(client, geo_dir):
    bid = new_cafe(client)
    body = client.get(f"/api/businesses/{bid}/site").json()
    assert body["status"] == "no_point" and body["available"] and body["covered"]
    assert body["start"] == {"lat": 41.28, "lon": 69.21, "from": "district"}
    assert body["competitors"] is None and body["point"] is None
    assert body["radii"] == [300, 500, 1000]


def test_saving_the_point(client, geo_dir):
    bid = new_cafe(client)
    response = client.put(f"/api/businesses/{bid}/site/point", json={"lat": LAT, "lon": LON})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok" and body["point"] == {"lat": LAT, "lon": LON}
    assert body["competitors"]["count"] == 3 and body["residents"]["count"] == 300
    assert body["sources"][0]["id"] == "osm" and body["sources"][0]["date"] == "2026-10-09"
    assert body["data_date"] == "2026-10-09"
    assert "OpenStreetMap" in body["attribution"]

    business = client.get(f"/api/businesses/{bid}").json()["business"]
    assert (business["lat"], business["lon"]) == (LAT, LON)
    with db.session() as session:
        types = [e.type for e in events_after(session, bid, 0)]
    assert "site.updated" in types and "fact.recorded" in types

    # The headline figures are sourced facts the plan lists and its text may quote.
    facts = client.get(f"/api/businesses/{bid}/plan").json()["facts"]
    assert sorted(f["value"] for f in facts) == [3, 300]

    wider = client.get(f"/api/businesses/{bid}/site?radius=1000&lang=ru").json()
    assert wider["radius"] == 1000 and wider["competitors"]["count"] == 4
    assert client.get(f"/api/businesses/{bid}/site?radius=5").status_code == 422


def test_moving_the_point_replaces_its_facts(client, geo_dir):
    bid = new_cafe(client)
    client.put(f"/api/businesses/{bid}/site/point", json={"lat": LAT, "lon": LON})
    client.put(f"/api/businesses/{bid}/site/point", json={"lat": LAT + 0.02, "lon": LON})
    facts = client.get(f"/api/businesses/{bid}/plan").json()["facts"]
    assert sorted(f["value"] for f in facts) == [0, 0]
    client.delete(f"/api/businesses/{bid}/site/point")
    assert client.get(f"/api/businesses/{bid}/plan").json()["facts"] == []


def test_point_outside_the_covered_area(client, geo_dir):
    bid = new_cafe(client)
    response = client.put(f"/api/businesses/{bid}/site/point", json={"lat": 39.65, "lon": 66.96})
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "outside_area"
    assert client.get(f"/api/businesses/{bid}").json()["business"]["lat"] is None


def test_business_outside_tashkent(client, geo_dir):
    bid = new_cafe(client, region="Samarqand viloyati", district="Samarqand shahri")
    body = client.get(f"/api/businesses/{bid}/site").json()
    assert body["status"] == "outside" and body["covered"] is False and body["start"] is None


def test_without_map_data_the_page_still_works(client):
    bid = new_cafe(client)
    body = client.get(f"/api/businesses/{bid}/site").json()
    assert body["status"] == "no_data" and body["available"] is False
    saved = client.put(f"/api/businesses/{bid}/site/point", json={"lat": LAT, "lon": LON})
    assert saved.status_code == 200 and saved.json()["point"] == {"lat": LAT, "lon": LON}
    assert client.get(f"/api/businesses/{bid}/plan").status_code == 200


def test_tiles_answer_range_requests(client, geo_dir):
    whole = client.get("/geo/tashkent.pmtiles")
    assert whole.status_code == 200 and len(whole.content) == 1024
    part = client.get("/geo/tashkent.pmtiles", headers={"Range": "bytes=10-19"})
    assert part.status_code == 206
    assert part.content == bytes(range(10, 20))
    assert part.headers["content-range"] == "bytes 10-19/1024"
    # Only map files are served: not the data files, and nothing outside the folder.
    assert client.get("/geo/places.json.gz").status_code == 404
    (geo_dir.parent / "secret.json").write_text("{}", encoding="utf-8")
    assert client.get("/geo/%2e%2e/secret.json").status_code == 404
    assert client.get("/geo/missing.pbf").status_code == 404


# ---------------------------------------------------------------- plan


def test_plan_market_section_quotes_the_site(client, geo_dir):
    bid = new_cafe(client)
    plan = client.get(f"/api/businesses/{bid}/plan").json()
    market = next(s for s in plan["sections"] if s["id"] == "market")
    assert all(b.get("title") != site_title("uz") for b in market["blocks"])

    client.put(f"/api/businesses/{bid}/site/point", json={"lat": LAT, "lon": LON})
    plan = client.get(f"/api/businesses/{bid}/plan").json()
    market = next(s for s in plan["sections"] if s["id"] == "market")
    block = next(b for b in market["blocks"] if b.get("title") == site_title("uz"))
    values = [value for _, value in block["items"]]
    assert values == ["kamida 3 ta", "kamida 2 ta", "taxminan 300 kishi"]
    nearest = next(b for b in market["blocks"] if b["type"] == "table")
    assert nearest["rows"][1][0] == "nomi xaritada yo'q"
    assert nearest["rows"][0][2] == "100 m"

    ru = client.get(f"/api/businesses/{bid}/plan?lang=ru").json()
    ru_market = next(s for s in ru["sections"] if s["id"] == "market")
    assert any(b.get("title") == site_title("ru") for b in ru_market["blocks"])

    # The figures in the block may be quoted; an invented one may not.
    url = f"/api/businesses/{bid}/plan/sections/market/narrative"
    ok = client.put(url, json={"markdown": "Atrofda taxminan 300 kishi yashaydi.", "lang": "uz"})
    assert ok.status_code == 200
    bad = client.put(url, json={"markdown": "Atrofda 4 500 kishi yashaydi.", "lang": "uz"})
    assert bad.status_code == 422


def site_title(lang: str) -> str:
    from app.plan.i18n import tr

    return tr(lang, "market.site_title", radius="500")


# ---------------------------------------------------------------- the real files

REAL = Path(__file__).resolve().parents[2] / "geo"


@pytest.mark.skipif(not (REAL / "places.json.gz").exists(), reason="geo/ files not built")
def test_real_map_data(monkeypatch):
    monkeypatch.setenv("APP_GEO_DIR", str(REAL))
    geo = places.load()
    assert len(geo.places) > 10_000 and len(geo.people) > 10_000
    assert geo.covered(LAT, LON) and not geo.covered(39.65, 66.96)
    assert geo.district_point("1726294") is not None
    result = site.analyse(geo, "cafe", LAT, LON, 500, "uz")
    assert result["competitors"]["count"] > 0 and result["residents"]["count"] > 0
