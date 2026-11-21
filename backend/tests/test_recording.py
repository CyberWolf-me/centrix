"""A recorded run replays as a run: the same lines, at a capped pace, and the same saved plan."""

from __future__ import annotations

import json

from app import db
from app.agent import recording
from app.db import Business
from tests.test_api import DILNOZA
from tests.test_english_backend import client, events_of  # noqa: F401

SAMPLE = DILNOZA | {"district": "Chilonzor tumani", "region": "Toshkent shahri"}


def _new(client, **extra) -> str:  # noqa: F811
    return client.post("/api/businesses", json=SAMPLE | extra).json()["business"]["id"]


def _record(client, tmp_path, monkeypatch) -> dict:  # noqa: F811
    bid = _new(client)
    client.post(f"/api/businesses/{bid}/runs", json={"lang": "en", "replay": False})
    run = client.get(f"/api/businesses/{bid}/runs/latest").json()["run"]
    assert run["status"] == "done" and run["replay"] is False
    with db.session() as session:
        made = recording.export(session, run["id"])
    folder = tmp_path / "recordings"
    folder.mkdir()
    (folder / "sample-cafe-en.json").write_text(json.dumps(made), encoding="utf-8")
    monkeypatch.setattr(recording, "RECORDINGS_DIR", folder)
    return made


def test_a_recording_keeps_what_was_said_and_saved(client, tmp_path, monkeypatch):  # noqa: F811
    made = _record(client, tmp_path, monkeypatch)
    assert made["meta"]["lang"] == "en" and made["meta"]["status"] == "done"
    kinds = {item["do"] for item in made["timeline"]}
    assert kinds == {"say", "tool"}  # the example runner records no web facts
    saves = [i for i in made["timeline"] if i.get("name") == "save_section"]
    assert len(saves) >= 10
    times = [i["t"] for i in made["timeline"]]
    assert times == sorted(times)
    assert all("run_id" not in i for i in made["timeline"])


def test_the_same_business_replays_the_recording(client, tmp_path, monkeypatch):  # noqa: F811
    made = _record(client, tmp_path, monkeypatch)
    pauses: list[float] = []
    monkeypatch.setattr(recording, "_pause", pauses.append)

    bid = _new(client)
    assert client.post(f"/api/businesses/{bid}/runs", json={"lang": "en"}).status_code == 202
    run = client.get(f"/api/businesses/{bid}/runs/latest").json()["run"]
    assert run["replay"] is True and run["status"] == "done", run["detail"]
    assert run["detail"].startswith("replay=sample-cafe-en")
    (started,) = events_of(bid, "run.started")
    assert started["replay"] is True

    said = [p["text"] for p in events_of(bid, "run.activity")]
    recorded = [i["text"] for i in made["timeline"] if i.get("type") == "run.activity"]
    assert said == recorded
    assert all(p <= recording.GAP_CAP_SECONDS for p in pauses)
    plan = client.get(f"/api/businesses/{bid}/plan?lang=en").json()
    assert all(s["narrative"] for s in plan["sections"] if s["id"] != "appendix")


def test_another_business_or_language_gets_a_fresh_run(client, tmp_path, monkeypatch):  # noqa: F811
    _record(client, tmp_path, monkeypatch)
    other = _new(client, own_funds=160_000_000)
    client.post(f"/api/businesses/{other}/runs", json={"lang": "en"})
    assert client.get(f"/api/businesses/{other}/runs/latest").json()["run"]["replay"] is False
    same = _new(client)
    client.post(f"/api/businesses/{same}/runs", json={"lang": "ru"})
    assert client.get(f"/api/businesses/{same}/runs/latest").json()["run"]["replay"] is False
    with db.session() as session:
        a = recording.fingerprint(session, session.get(Business, same))
        b = recording.fingerprint(session, session.get(Business, other))
    assert a != b
