""" "Skip" on the review screen: the review going now drops its pauses and finishes at once."""

import threading
import time

import pytest
from fastapi.testclient import TestClient

from app import db
from app.agent import review_plain
from app.db import AgentRun
from app.main import create_app


def test_a_pause_ends_when_its_review_is_skipped():
    def wait():
        review_plain.CURRENT.run_id = 7
        review_plain._pause(10)

    worker = threading.Thread(target=wait)
    began = time.monotonic()
    worker.start()
    time.sleep(0.2)
    review_plain.hurry(7)
    worker.join(2)
    try:
        assert not worker.is_alive()
        assert time.monotonic() - began < 2
    finally:
        review_plain.done_with(7)


def test_other_reviews_keep_their_pace():
    review_plain.hurry(8)
    try:
        review_plain.CURRENT.run_id = 9
        began = time.monotonic()
        review_plain._pause(0.3)
        assert time.monotonic() - began >= 0.25
    finally:
        review_plain.CURRENT.run_id = None
        review_plain.done_with(8)


@pytest.fixture
def client():
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


def test_skip_marks_only_a_running_review(client):
    wid = client.post("/api/workspaces", json={"kind": "personal"}).json()["id"]
    assert client.post(f"/api/workspaces/{wid}/runs/latest/skip").json() == {"run": None}

    with db.session() as s:
        run = AgentRun(business_id=wid, kind="review", mode="example", language="en")
        s.add(run)
        s.commit()
        run_id = run.id
    try:
        out = client.post(f"/api/workspaces/{wid}/runs/latest/skip").json()
        assert out["run"]["id"] == run_id
        assert run_id in review_plain._HURRY
    finally:
        review_plain.done_with(run_id)
    assert client.post("/api/workspaces/missing/runs/latest/skip").status_code == 404
