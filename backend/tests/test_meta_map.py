"""The start screen's small map: the covered area, district points and a competitor count
for a business that is not saved yet. Runs on the tiny made-up map from test_site."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from test_site import LAT, LON, write_geo

from app import db
from app.main import create_app


@pytest.fixture
def client():
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture
def geo_dir(tmp_path, monkeypatch):
    folder = write_geo(tmp_path / "geo")
    monkeypatch.setenv("APP_GEO_DIR", str(folder))
    return folder


def test_map_meta_lists_the_area_and_district_points(client, geo_dir):
    body = client.get("/api/meta/map").json()
    assert body["available"] is True
    (district,) = body["districts"]
    assert district | {"names": None} == {
        "code": "1726294",
        "lat": 41.28,
        "lon": 69.21,
        "names": None,
    }
    # The official names, English included.
    assert district["names"] == {
        "uz": "Chilonzor tumani",
        "ru": district["names"]["ru"],
        "en": "Chilanzar district",
    }
    assert len(body["bounds"]) == 4 and len(body["area"]) == 5
    assert body["city"] == {"lat": pytest.approx(LAT + 0.01), "lon": pytest.approx(LON + 0.01)}


def test_map_meta_without_map_data(client):
    body = client.get("/api/meta/map").json()
    assert body == {"available": False, "city": None, "bounds": None, "area": [], "districts": []}


def test_around_counts_competitors_as_a_minimum(client, geo_dir):
    response = client.get(
        "/api/meta/around", params={"type": "cafe", "lat": LAT, "lon": LON, "lang": "ru"}
    )
    body = response.json()
    assert response.status_code == 200
    assert body["covered"] is True and body["radius"] == 500
    # Bistro, the unnamed coffee shop and Dolce are within 500 m; Far Cafe is not.
    assert body["competitors"]["count"] == 3 and body["competitors"]["minimum"] is True
    assert body["competitors"]["headline"]
    wider = client.get(
        "/api/meta/around", params={"type": "cafe", "lat": LAT, "lon": LON, "radius": 1000}
    )
    assert wider.json()["competitors"]["count"] == 4


def test_around_outside_the_map_and_unknown_type(client, geo_dir):
    outside = client.get("/api/meta/around", params={"type": "cafe", "lat": 39.65, "lon": 66.96})
    assert outside.json()["covered"] is False and outside.json()["competitors"] is None
    unknown = client.get("/api/meta/around", params={"type": "rocket", "lat": LAT, "lon": LON})
    assert unknown.status_code == 422


def test_around_stores_nothing(client, geo_dir):
    client.get("/api/meta/around", params={"type": "cafe", "lat": LAT, "lon": LON})
    with db.session() as s:
        assert s.query(db.Business).count() == 0
