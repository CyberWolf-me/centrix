"""Questions about one's own money: the model's words, the calculators' figures."""

import pytest

from app import db as database
from app.agent.extract import ExtractUnavailable
from app.config import get_settings
from app.db import Business
from app.money import ask, personas
from app.plan import fmt


@pytest.fixture
def sardor():
    get_settings.cache_clear()
    database.init_engine("sqlite://")
    with database.session() as db:
        business = Business(kind="personal", business_type="personal", language="en")
        db.add(business)
        db.flush()
        personas.seed(db, business, "sardor")
        db.commit()
        yield db, business


def test_an_answer_with_the_workspace_figures_is_passed_on(sardor, monkeypatch):
    db, business = sardor
    seen = {}

    def model(system, text, max_tokens=900):
        seen["system"], seen["task"] = system, text
        return {"answer": f"You spend about {fmt.money(15_919_150, 'en')} a month."}

    monkeypatch.setattr(ask, "ask_json", model)
    out = ask.answer(db, business, "  How much do I\nspend?  ", "en")
    assert out == {
        "answer": f"You spend about {fmt.money(15_919_150, 'en')} a month.",
        "source": "ai",
        "question": "How much do I spend?",
    }
    assert "Never calculate" in seen["system"]
    assert '"this_month"' in seen["task"] and "Groceries" in seen["task"]


def test_an_invented_figure_is_asked_for_again_and_then_dropped(sardor, monkeypatch):
    db, business = sardor
    tasks = []

    def model(system, text, max_tokens=900):
        tasks.append(text)
        return {"answer": "You could save 7 777 777 UZS a year."}

    monkeypatch.setattr(ask, "ask_json", model)
    out = ask.answer(db, business, "How much can I save?", "en")
    assert len(tasks) == 2 and "not in the data" in tasks[1] and "7 777 777" in tasks[1]
    assert out["source"] == "rules"
    assert "7 777 777" not in out["answer"]
    assert fmt.money(19_000_000, "en") in out["answer"]


def test_without_a_model_the_headline_figures_answer(sardor, monkeypatch):
    db, business = sardor

    def model(system, text, max_tokens=900):
        raise ExtractUnavailable("no provider")

    monkeypatch.setattr(ask, "ask_json", model)
    out = ask.answer(db, business, "Qancha sarflayman?", "uz")
    assert out["source"] == "rules" and "so'm" in out["answer"]
