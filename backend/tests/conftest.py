"""Shared test setup: no test may reach the statistics agency's site."""

import os
from pathlib import Path

import httpx
import pytest

from app.market import siat

FIXTURES = Path(__file__).parent / "fixtures" / "siat"


# The tests decide for themselves whether there is a voice: a developer's own switch in
# `.env` (APP_VOICE_OFF, to save credits) must not reach them.
os.environ["APP_VOICE_OFF"] = "0"


@pytest.fixture(autouse=True)
def no_statistics_network(tmp_path, monkeypatch):
    """An empty cache and a dead network, unless a test sets up its own."""

    def offline(url, params=None, timeout=None):
        raise httpx.ConnectError("no network in tests")

    cache = tmp_path / "siat-cache"
    cache.mkdir()
    monkeypatch.setattr(siat, "CACHE_DIR", cache)
    monkeypatch.setattr(siat, "_fetch_json", offline)
    return cache


@pytest.fixture(autouse=True)
def no_map_data(tmp_path, monkeypatch):
    """No map data unless a test brings its own, so results never depend on `geo/`."""
    folder = tmp_path / "no-geo"
    monkeypatch.setenv("APP_GEO_DIR", str(folder))
    return folder


@pytest.fixture
def offline_stats(no_statistics_network):
    """District statistics served from the saved test files."""
    for f in FIXTURES.glob("*.json"):
        (no_statistics_network / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    return no_statistics_network


@pytest.fixture(autouse=True)
def no_model_sorting(monkeypatch):
    """An upload asks the model about rows the rules do not know: never from a test (the
    developer's own keys in `.env` must not be spent, and the answer would not be the same
    twice). A test of that step puts its own answer in place."""
    from app.money import categories

    monkeypatch.setattr(categories, "classify_with_model", lambda *args, **kwargs: [])
