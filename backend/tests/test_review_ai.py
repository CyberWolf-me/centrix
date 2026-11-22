"""The review led by the model, on a fake provider and a fake bank page: no network, no key."""

import json

import httpx
import pytest
from sqlalchemy import select

from app import db as database
from app.agent import compat, review, review_replay, runs
from app.api.money import PERSONAS
from app.config import get_settings
from app.db import Business, Event
from app.money import personas, rules
from app.money.models import Offer, Proposal, Txn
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
    # No recordings here: a sample persona's first review would replay one.
    monkeypatch.setattr(review_replay, "RECORDINGS_DIR", tmp_path / "no-recordings")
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


def scripted(bank_page: str) -> list:
    """One page read, one offer taken and one refused, one finding worded and one refused."""
    m = lambda value: fmt.money(value, "en")
    recorded = {
        "kind": "deposit",
        "bank": "NBU",
        "name": "Yangi imkoniyat",
        "term_months": 13,
        "source_url": bank_page,
        "quote": "Ставка 19% годовых, срок 13 месяцев.",
    }
    return [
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


def test_the_model_researches_and_words_the_findings_and_code_keeps_the_numbers(world):
    db, business, script, requests = world
    bank_page = rules.load_deposits()[0].url
    m = lambda value: fmt.money(value, "en")
    script += scripted(bank_page)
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
    assert len(found) == 7 and all(p.author == "rules" for p in found)
    assert all(o.source == "file" for o in db.scalars(select(Offer)))
    assert any("saved list" in text for text in notes(db))


def test_a_recorded_review_replays_without_the_model_or_the_web(world, monkeypatch, tmp_path):
    db, business, script, requests = world
    m = lambda value: fmt.money(value, "en")
    script += scripted(rules.load_deposits()[0].url)
    run = runs.start_review_run(db, business, "en", background=False, replay=False)
    assert (run.status, run.mode) == ("done", "ai")
    made = review_replay.export(db, run.id)
    assert made["meta"]["persona"] == "sardor" and made["meta"]["lang"] == "en"
    assert [item["do"] for item in made["timeline"]].count("offer") == 1
    assert len(made["words"]) == 1
    folder = tmp_path / "recordings"
    folder.mkdir()
    (folder / "sardor-en.json").write_text(json.dumps(made, ensure_ascii=False), "utf-8")
    monkeypatch.setattr(review_replay, "RECORDINGS_DIR", folder)

    def no_web(self, url, timeout):
        raise AssertionError("a replay must not read the web")

    monkeypatch.setattr(Research, "_fetch", no_web)
    asked = len(requests)
    other = Business(kind="personal", business_type="personal", language="en")
    db.add(other)
    db.flush()
    personas.seed(db, other, "sardor")
    db.commit()

    again = runs.start_review_run(db, other, "en", background=False)

    assert again.status == "done", again.detail
    assert again.detail.startswith("replay=sardor-en of: ")
    assert runs.run_view(again)["replay"] is True
    assert len(requests) == asked  # the model was not asked
    web = db.scalars(
        select(Offer).where(Offer.business_id == other.id, Offer.source == "web")
    ).all()
    assert [(o.rate, o.term_months, o.name) for o in web] == [(19.0, 13, "Yangi imkoniyat")]
    assert web[0].as_of.isoformat() == made["meta"]["recorded_on"]
    said = [
        e.payload
        for e in db.scalars(select(Event).where(Event.business_id == other.id).order_by(Event.id))
        if e.type == "run.activity" and e.payload.get("run_id") == again.id
    ]
    shown = [p for p in said if p.get("kind") == "offer" and p["offer"]["source"] == "web"]
    assert len(shown) == 1 and "Read on the bank's page on" in shown[0]["text"]
    assert any(p.get("kind") == "read" for p in said)
    found = db.scalars(
        select(Proposal).where(Proposal.business_id == other.id).order_by(Proposal.id)
    ).all()
    # The recorded words, checked against today's figures; the action points at this
    # workspace's own offer.
    assert found[0].author == "agent"
    assert found[0].title == f"Let your spare {m(2_100_000)} earn 19%"
    assert found[0].action["params"]["offer_id"] == web[0].id
    assert found[1].author == "rules"

    # The next review of the same workspace is a fresh one.
    assert runs.start_review_run(db, other, "en", background=False, plain=True).detail[:7] != (
        "replay="
    )
    # A changed statement is no longer the recorded persona.
    row = db.scalars(
        select(Txn).where(Txn.business_id == other.id, Txn.source == "statement")
    ).first()
    row.amount += 1
    db.commit()
    assert review_replay.find(db, other, "en") is None
    assert review_replay.find(db, business, "ru") is None


def test_the_shipped_recordings_fit_the_sample_personas_and_their_words_still_pass(monkeypatch):
    """Each recording belongs to its persona's statement as it is today, and every finding
    worded by the model keeps those words on replay: nothing falls back to plain wording."""
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_ACTION_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    get_settings.cache_clear()
    found = review_replay.recordings()
    assert {path.stem for path, _ in found} == {
        f"{persona}-{lang}"
        for persona in ("sardor", "shirin", "aziza")
        for lang in ("uz", "ru", "en")
    }
    for path, recording in found:
        meta = recording["meta"]
        database.init_engine("sqlite://")
        with database.session() as db:
            business = Business(
                kind=meta["kind"],
                business_type=PERSONAS[meta["persona"]][1],
                language=meta["lang"],
            )
            db.add(business)
            db.flush()
            personas.seed(db, business, meta["persona"])
            db.commit()
            run = runs.start_review_run(db, business, meta["lang"], background=False)
            assert run.status == "done" and run.detail.startswith(f"replay={path.stem} of: ")
            made = db.scalars(select(Proposal).where(Proposal.business_id == business.id)).all()
            worded = [p for p in made if p.author == "agent"]
            assert len(worded) == len(recording["words"]), path.stem
            web = db.scalars(
                select(Offer).where(Offer.business_id == business.id, Offer.source == "web")
            ).all()
            assert len(web) == len(recording["offers"]), path.stem
    get_settings.cache_clear()
