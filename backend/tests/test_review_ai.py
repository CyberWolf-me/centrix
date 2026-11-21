"""The review led by the model, on a fake provider and a fake bank page: no network, no key."""

import json

import httpx
import pytest
from sqlalchemy import select

from app import db as database
from app.agent import compat, review, runs
from app.config import get_settings
from app.db import Business, Event
from app.money import personas, rules
from app.money.models import Offer, Proposal
from app.plan import fmt
from app.research import search
from app.research.session import Research

KEY = "sk-test-0123456789abcdef"
PAGE = (
    "Вклад «Yangi imkoniyat» в национальной валюте. Ставка 19% годовых, срок 13 месяцев. "
    "Минимальная сумма вклада 1 000 000 сум. Проценты выплачиваются ежемесячно."
)


def answer(content=None, *calls):
    message = {"role": "assistant", "content": content}
    if calls:
        message["tool_calls"] = list(calls)
    finish = "tool_calls" if calls else "stop"
    return {"id": "r", "choices": [{"index": 0, "message": message, "finish_reason": finish}]}


def call(call_id, tool, **args):
    arguments = json.dumps(args, ensure_ascii=False)
    return {"id": call_id, "type": "function", "function": {"name": tool, "arguments": arguments}}


@pytest.fixture
def world(monkeypatch, tmp_path):
    for name, value in {
        "APP_AGENT_MODE": "auto",
        "APP_EXAMPLE_STEP_SECONDS": "0",
        "APP_ACTION_STEP_SECONDS": "0",
        "APP_RUN_IN_BACKGROUND": "false",
        "APP_PACKS_DIR": str(tmp_path / "packs"),
        "APP_LLM_BASE_URL": "https://llm.example/v1/",
        "APP_LLM_API_KEY": KEY,
        "APP_LLM_MODEL": "deepseek-chat",
        "APP_LLM_BACKUP_ENABLED": "false",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    database.init_engine("sqlite://")
    script: list = []
    requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(json.loads(request.content))
        assert script, "the review asked the model more often than the script expects"
        return httpx.Response(200, json=script.pop(0))

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(compat, "_client", lambda timeout: httpx.Client(transport=transport))
    monkeypatch.setattr(compat, "_pause", lambda seconds: None)
    monkeypatch.setattr(search, "enabled", lambda: True)
    monkeypatch.setattr(Research, "_fetch", lambda self, url, timeout: (url, "Вклады", PAGE))
    with database.session() as db:
        business = Business(kind="personal", business_type="personal", language="en")
        db.add(business)
        db.flush()
        personas.seed(db, business, "sardor")
        db.commit()
        yield db, business, script, requests
    get_settings.cache_clear()


def notes(db) -> list[str]:
    rows = db.scalars(select(Event).where(Event.type == "run.activity").order_by(Event.id))
    return [e.payload.get("text", "") for e in rows if e.payload.get("kind") == "note"]


def test_the_model_researches_and_words_the_findings_and_code_keeps_the_numbers(world):
    db, business, script, requests = world
    bank_page = rules.load_deposits()[0].url
    m = lambda value: fmt.money(value, "en")
    recorded = {
        "kind": "deposit",
        "bank": "NBU",
        "name": "Yangi imkoniyat",
        "term_months": 13,
        "source_url": bank_page,
        "quote": "Ставка 19% годовых, срок 13 месяцев.",
    }
    script += [
        answer("I am opening the bank's deposit page.", call("c1", "read_page", url=bank_page)),
        answer(
            None,
            call("c2", "record_offer", rate=19, **recorded),
            call("c3", "record_offer", rate=25, **{**recorded, "name": "Not on the page"}),
        ),
        answer("One deposit is on the bank's page today."),
        answer(
            None,
            call(
                "c4",
                "propose_action",
                finding=0,
                title=f"Let your spare {m(2_100_000)} earn 19%",
                analysis=f"For 60 days your card never went below {m(6_412_300)}.",
                understanding=f"You keep {m(4_279_900)} for the month, and the rest only waits.",
                decision=f"The 13-month deposit pays about {m(399_000)} a year.",
                risks=["The money is locked for 13 months."],
            ),
            call(
                "c5",
                "propose_action",
                finding=1,
                title="Cancel Spotify",
                analysis=f"You pay {m(999_999)} a month for films.",
                understanding="You pay twice.",
                decision="Stop it.",
                risks=["You lose your lists."],
            ),
        ),
        answer("done"),
        answer("done"),
    ]
    run = runs.start_review_run(db, business, "en", background=False)
    assert (run.status, run.mode) == ("done", "ai")
    assert not script

    # Research: the rate on the page is an offer; the one the page does not state is refused.
    web = db.scalars(select(Offer).where(Offer.source == "web")).all()
    assert [(o.rate, o.term_months, o.name) for o in web] == [(19.0, 13, "Yangi imkoniyat")]
    assert web[0].bank == rules.load_deposits()[0].bank  # our spelling of the bank's name
    assert "19%" in web[0].note
    refused = json.loads(requests[2]["messages"][-1]["content"])
    assert "error" in refused and "25" in refused["error"]
    # Our dated copy of that bank's 13-month deposit is not listed beside today's.
    host = review._host(bank_page)
    same = [
        o
        for o in db.scalars(select(Offer).where(Offer.kind == "deposit"))
        if review._host(o.url) == host and o.term_months == 13
    ]
    assert len(same) == 1

    found = db.scalars(select(Proposal).order_by(Proposal.id)).all()
    deposit, overlap = found[0], found[1]
    # The model's words, the calculators' figures, the code's own account of the action.
    assert deposit.author == "agent"
    assert deposit.title == f"Let your spare {m(2_100_000)} earn 19%"
    assert deposit.action["params"] == {"offer_id": web[0].id, "amount": 2_100_000, "from": "card"}
    assert deposit.impact_yearly == 399_000
    assert "practice bank" in deposit.steps["action"]
    # A text with a number that is not the finding's keeps the plain wording.
    assert overlap.author == "rules"
    assert "999" not in json.dumps(overlap.steps)
    assert overlap.title.startswith("Cancel Spotify: ")
    asked_again = requests[5]["messages"][-1]["content"]
    assert "Still to write" in asked_again and "1" in asked_again


def test_a_provider_that_fails_leaves_a_whole_review(world):
    db, business, script, _ = world
    script += [{"error": {"message": "overloaded"}}] * 12
    run = runs.start_review_run(db, business, "en", background=False)
    assert run.status == "done"
    found = db.scalars(select(Proposal)).all()
    assert len(found) == 6 and all(p.author == "rules" for p in found)
    assert all(o.source == "file" for o in db.scalars(select(Offer)))
    assert any("saved list" in text for text in notes(db))
