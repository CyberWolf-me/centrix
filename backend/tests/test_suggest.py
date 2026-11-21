"""Suggested spots in a district for an owner without a pin. Runs on the real map data in
`geo/` (skipped when it is not on this machine), because the point is that the figures match
what the site analysis says at the same spots."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app import db
from app.config import REPO_ROOT
from app.main import create_app
from app.market import places, site, suggest
from app.market.places import distance_m

REAL_GEO = REPO_ROOT / "geo"
CHILONZOR = "1726294"
pytestmark = pytest.mark.skipif(
    not (REAL_GEO / places.PLACES_FILE).is_file(), reason="no map data in geo/"
)


@pytest.fixture(scope="module")
def geo():
    return places.load(REAL_GEO)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("APP_GEO_DIR", str(REAL_GEO))
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


@pytest.mark.parametrize("business_type", ["cafe", "pharmacy", "barber"])
def test_three_spots_inside_the_district_and_apart(geo, business_type):
    body = suggest.suggest(geo, business_type, CHILONZOR, "en")
    assert body["available"] is True
    spots = body["spots"]
    assert len(spots) == 3
    for spot in spots:
        assert suggest.inside_district(CHILONZOR, spot["lat"], spot["lon"])
        assert geo.covered(spot["lat"], spot["lon"])
        assert spot["residents"] >= suggest.MIN_RESIDENTS
        # Foot traffic: at least K places that bring people, and a metro or bazaar nearby.
        assert spot["anchor_count"] >= body["min_anchors"] >= suggest.MIN_K
        if body["hub_within_m"]:
            assert spot["nearest"]["distance_m"] <= body["hub_within_m"]
    for i, a in enumerate(spots):
        for b in spots[i + 1 :]:
            assert distance_m(a["lat"], a["lon"], b["lat"], b["lon"]) >= suggest.MIN_APART_M


def test_figures_match_the_site_analysis(geo):
    body = suggest.suggest(geo, "cafe", CHILONZOR, "ru")
    for spot in body["spots"]:
        facts = site.analyse(geo, "cafe", spot["lat"], spot["lon"], site.DEFAULT_RADIUS, "ru")
        assert spot["residents"] == facts["residents"]["count"]
        assert spot["competitors"] == facts["competitors"]["count"]
        # The map's anchors, less bazaars of building materials, metal and the like.
        around = [
            a
            for a, _ in geo.anchors_near(spot["lat"], spot["lon"], site.DEFAULT_RADIUS)
            if a.kind in site.ANCHOR_KINDS
        ]
        assert len(around) == facts["anchors"]["count"]
        assert spot["anchor_count"] == sum(1 for a in around if suggest.draws_people(a))
        listed = [(a["kind"], a["name"], a["distance_m"]) for a in spot["anchors"]]
        kept = [a for a in facts["anchors"]["items"] if a["kind"] != "bazaar"]
        if all(a["kind"] != "bazaar" for a in spot["anchors"]):
            assert listed == [(a["kind"], a["name"], a["distance_m"]) for a in kept][: len(listed)]


def test_order_follows_the_stated_rule(geo):
    spots = suggest.suggest(geo, "cafe", CHILONZOR, "en")["spots"]
    ratios = [s["residents"] / (s["competitors"] + 1) for s in spots]
    assert ratios == sorted(ratios, reverse=True)
    # No candidate that meets the foot-traffic conditions beats the first spot.
    result = suggest.ranked(geo, "cafe", CHILONZOR, 3)
    cats, _ = site.business_categories("cafe")
    best = max(
        c.residents / (len(geo.nearby(c.lat, c.lon, 500, cats)) + 1)
        for c in suggest.candidates(geo, CHILONZOR)
        if len(c.anchors) >= result.min_anchors and (not result.hub or c.hub_m is not None)
    )
    assert ratios[0] == best


def test_k_is_the_districts_75th_percentile_at_least_three(geo):
    points = suggest.candidates(geo, CHILONZOR)
    counts = sorted(len(c.anchors) for c in points)
    k = suggest.district_k(points)
    assert k >= suggest.MIN_K
    share = sum(1 for n in counts if n <= k) / len(counts)
    assert share >= 0.75 or k == suggest.MIN_K
    body = suggest.suggest(geo, "cafe", CHILONZOR, "en")
    assert body["min_anchors"] == k and body["hub_within_m"] == suggest.HUB_M
    assert f"at least {k} places" in body["rule"]


def test_relaxing_drops_the_hub_first_then_lowers_k():
    assert suggest.steps(4) == [
        (4, True),
        (4, False),
        (3, False),
        (2, False),
        (1, False),
        (0, False),
    ]


def test_bazaars_that_do_not_bring_people_on_foot(geo):
    bazaars = {a.name_ru or a.name: a for a in geo.anchors if a.kind == "bazaar"}
    for name in ("Стройматериалы", "Рынок металла", "Посудный рынок", "Автобарахолка"):
        assert not suggest.draws_people(bazaars[name])
    for name in ("Чорсу базар", "Алайский базар", "Чиланзар базар", "Куйлюкский базар"):
        assert suggest.draws_people(bazaars[name])
    # Never offered as the nearest metro or bazaar either.
    for spot in suggest.suggest(geo, "cafe", CHILONZOR, "ru")["spots"]:
        assert "Стройматериал" not in (spot["nearest"]["name"] or "")


def test_nearest_metro_or_bazaar(geo):
    for spot in suggest.suggest(geo, "cafe", CHILONZOR, "uz")["spots"]:
        nearest = spot["nearest"]
        assert nearest is not None and nearest["kind"] in ("metro", "bazaar")
        assert nearest["distance_m"] <= suggest.NEAREST_REACH_M


@pytest.mark.parametrize("code", ["9999999", "1703203", None, "all"])
def test_unknown_or_outside_tashkent_is_unavailable(geo, code):
    body = suggest.suggest(geo, "cafe", code, "uz")
    assert body["available"] is False and body["spots"] == []


def test_second_call_is_cached(geo):
    first = suggest.ranked(geo, "cafe", CHILONZOR, 3)
    assert suggest.ranked(geo, "cafe", CHILONZOR, 3) is first


@pytest.mark.parametrize(
    ("lang", "word", "district"),
    [
        ("uz", "raqobatchi", "Chilonzor"),
        ("ru", "конкурент", "Чиланзар"),
        ("en", "competitor", "Chilanzar"),
    ],
)
def test_endpoint_in_each_language(client, lang, word, district):
    response = client.get(
        "/api/meta/suggest", params={"type": "cafe", "district": CHILONZOR, "lang": lang}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True and len(body["spots"]) == 3
    assert word in body["rule"] and str(body["min_anchors"]) in body["rule"]
    assert body["district"]["code"] == CHILONZOR and district in body["district"]["name"]
    spot = body["spots"][0]
    assert set(spot) >= {"lat", "lon", "residents", "competitors", "anchors", "nearest"}


def test_city_three_spots_from_three_districts(geo):
    body = suggest.suggest_city(geo, "cafe", "en")
    assert body["available"] is True and body["scope"] == "city"
    spots = body["spots"]
    assert len(spots) == 3
    codes = [s["district"]["code"] for s in spots]
    assert len(set(codes)) == 3
    for spot in spots:
        assert spot["district"]["name"]
        assert suggest.inside_district(spot["district"]["code"], spot["lat"], spot["lon"])
    for i, a in enumerate(spots):
        for b in spots[i + 1 :]:
            assert distance_m(a["lat"], a["lon"], b["lat"], b["lon"]) >= suggest.MIN_APART_M


def test_city_spot_is_its_districts_top_spot(geo):
    for spot in suggest.suggest_city(geo, "cafe", "ru")["spots"]:
        code = spot["district"]["code"]
        top = suggest.suggest(geo, "cafe", code, "ru")
        mine = {
            k: v for k, v in spot.items() if k not in ("district", "min_anchors", "hub_within_m")
        }
        assert mine == top["spots"][0]
        assert spot["min_anchors"] == top["min_anchors"]
        assert spot["hub_within_m"] == top["hub_within_m"]


def test_city_order_follows_the_rule(geo):
    spots = suggest.suggest_city(geo, "cafe", "en")["spots"]
    ratios = [s["residents"] / (s["competitors"] + 1) for s in spots]
    assert ratios == sorted(ratios, reverse=True)
    # No district's top spot beats the first one.
    tops = [
        suggest.suggest(geo, "cafe", code, "en")["spots"][0] for code in suggest.tashkent_codes(geo)
    ]
    assert ratios[0] == max(s["residents"] / (s["competitors"] + 1) for s in tops)
    assert "75" in suggest.suggest_city(geo, "cafe", "en")["rule"]


def test_city_is_cached_per_type(geo):
    first = suggest.city_ranked(geo, "cafe")
    assert suggest.city_ranked(geo, "cafe") is first
    assert suggest.city_ranked(geo, "pharmacy") is not first


def test_candidates_read_back_from_disk(geo, tmp_path, monkeypatch):
    suggest.warm(geo)
    monkeypatch.setattr(suggest, "CACHE_FILE", tmp_path / "candidates.json")
    codes = suggest.tashkent_codes(geo)
    suggest._write_cache(geo, codes)
    stored = suggest._read_cache(geo)
    assert set(stored) == set(codes)
    assert stored[CHILONZOR] == suggest.candidates(geo, CHILONZOR)


@pytest.mark.parametrize("params", [{}, {"district": "all"}, {"district": "1726"}])
def test_endpoint_city(client, params):
    body = client.get("/api/meta/suggest", params={"type": "cafe", "lang": "uz", **params}).json()
    assert body["available"] is True and body["scope"] == "city"
    assert len(body["spots"]) == 3
    assert body["district"]["code"] == "1726"
    assert all(s["district"]["code"].startswith("1726") for s in body["spots"])
    assert "tuman" in body["rule"]


def test_endpoint_district_scope_and_other_region(client):
    body = client.get("/api/meta/suggest", params={"type": "cafe", "district": CHILONZOR}).json()
    assert body["scope"] == "district" and body["available"] is True
    body = client.get("/api/meta/suggest", params={"type": "cafe", "district": "1703203"}).json()
    assert body["available"] is False and body["spots"] == []


def test_endpoint_unknown_district_and_type(client):
    body = client.get("/api/meta/suggest", params={"type": "cafe", "district": "123"}).json()
    assert body["available"] is False and body["spots"] == []
    response = client.get("/api/meta/suggest", params={"type": "spaceport", "district": CHILONZOR})
    assert response.status_code == 422
