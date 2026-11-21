"""The research screen opens on the map: a plan run first says what is around the spot.

The line carries `topic: "site"`; every other activity line keeps its earlier shape.
"""

from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import db
from app.config import get_settings
from app.events import events_after
from app.main import create_app
from app.services import instant
from tests.test_site import CAFE, LAT, LON, write_geo


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    monkeypatch.setenv("APP_AGENT_MODE", "example")
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    monkeypatch.setenv("APP_LLM_BASE_URL", "")
    monkeypatch.setenv("APP_LLM_API_KEY", "")
    get_settings.cache_clear()
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c
    get_settings.cache_clear()


def activities(bid: str) -> list[dict]:
    with db.session() as session:
        return [e.payload for e in events_after(session, bid, 0) if e.type == "run.activity"]


def run(client, lang: str = "uz", point: bool = True) -> str:
    bid = client.post("/api/businesses", json=CAFE).json()["business"]["id"]
    if point:
        client.put(f"/api/businesses/{bid}/site/point", json={"lat": LAT, "lon": LON})
    assert client.post(f"/api/businesses/{bid}/runs", json={"lang": lang}).status_code == 202
    assert client.get(f"/api/businesses/{bid}/runs/latest").json()["run"]["status"] == "done"
    return bid


def test_the_run_opens_with_the_competitor_headline(client, tmp_path, monkeypatch):
    monkeypatch.setenv("APP_GEO_DIR", str(write_geo(tmp_path / "geo")))
    lines = activities(run(client))
    first = lines[0]
    assert first["topic"] == "site" and first["kind"] == "note" and first["url"] is None
    assert "500 m ichida kamida 3 ta raqobatchi" in first["text"]
    assert sum(1 for line in lines if line.get("topic")) == 1
    assert all({"run_id", "kind", "text", "url"} <= set(line) for line in lines)
    assert first["figures"][0] == {"key": "competitors", "value": 3, "unit": "places"}

    ru = activities(run(client, lang="ru"))[0]
    assert ru["topic"] == "site" and "не меньше 3" in ru["text"]


def test_without_a_point_the_run_says_so(client, tmp_path, monkeypatch):
    monkeypatch.setenv("APP_GEO_DIR", str(write_geo(tmp_path / "geo")))
    first = activities(run(client, point=False))[0]
    assert first["topic"] == "site" and "belgilanmagan" in first["text"]


def test_without_map_data_there_is_no_site_line(client):
    lines = activities(run(client, point=False))
    assert lines and not any("topic" in line for line in lines)


def test_a_plan_written_without_ai_is_flagged_but_not_labelled(client):
    bid = client.post("/api/businesses", json=CAFE).json()["business"]["id"]
    # Before any text is written there is nothing to flag.
    assert client.get(f"/api/businesses/{bid}/plan?lang=uz").json()["example"] is False
    bid = run(client)
    # The API still says how the text was written; the document itself carries no such label.
    assert client.get(f"/api/businesses/{bid}/plan?lang=uz").json()["example"] is True
    html = client.get(f"/api/businesses/{bid}/plan.html?lang=uz").text
    assert "namuna" not in html.lower()
    assert (
        "Ochiq ma’lumotlarga asoslangan baholar" in html
        or "Ochiq ma'lumotlarga asoslangan baholar" in html
    )
    # Only the Uzbek text was written, so the Russian document has nothing to label.
    assert client.get(f"/api/businesses/{bid}/plan?lang=ru").json()["example"] is False
