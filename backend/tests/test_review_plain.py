"""The review made without the AI: the sample workspace from statement to proposals."""

import re

import pytest
from sqlalchemy import select

from app import db as database
from app.agent import runs
from app.config import get_settings
from app.db import AgentRun, Business, Event
from app.money import personas
from app.money.models import BankAccount, Offer, Proposal

NBSP = chr(160)


@pytest.fixture
def sardor(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_ACTION_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    monkeypatch.setenv("APP_PACKS_DIR", str(tmp_path / "packs"))
    get_settings.cache_clear()
    database.init_engine("sqlite://")
    with database.session() as db:
        business = Business(kind="personal", business_type="personal", language="en")
        db.add(business)
        db.flush()
        personas.seed(db, business, "sardor")
        db.commit()
        yield db, business
    get_settings.cache_clear()


@pytest.fixture
def shirin(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_ACTION_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    monkeypatch.setenv("APP_PACKS_DIR", str(tmp_path / "packs"))
    get_settings.cache_clear()
    database.init_engine("sqlite://")
    with database.session() as db:
        business = Business(kind="business", business_type="confectionery", language="en")
        db.add(business)
        db.flush()
        personas.seed(db, business, "shirin")
        db.commit()
        yield db, business
    get_settings.cache_clear()


def review(db, business, lang="en") -> AgentRun:
    return runs.start_review_run(db, business, lang, background=False, plain=True)


def activities(db, kind: str) -> list[dict]:
    rows = db.scalars(select(Event).where(Event.type == "run.activity").order_by(Event.id))
    return [e.payload for e in rows if e.payload.get("kind") == kind]


def test_the_review_reads_sorts_researches_counts_and_proposes(sardor):
    db, business = sardor
    run = review(db, business)
    assert (run.status, run.kind, run.mode) == ("done", "review", "example")

    started = db.scalars(select(Event).where(Event.type == "run.started")).one().payload
    assert [s["id"] for s in started["steps"]] == ["read", "sort", "research", "calc", "propose"]
    steps = [e.payload["step"] for e in db.scalars(select(Event).where(Event.type == "run.step"))]
    assert steps == ["read", "sort", "research", "calc", "propose"]

    scans = activities(db, "scan")
    assert scans[-1]["done"] == scans[-1]["total"] == sum(len(s["rows"]) for s in scans)
    assert all(len(s["rows"]) <= 8 for s in scans)
    assert activities(db, "classify")[-1]["sorted_share"] == 1.0
    assert {s["kind"] for s in activities(db, "recurring")[0]["series"]} >= {"rent", "subscription"}
    asked = activities(db, "ask")
    assert len(asked) == 1 and asked[0]["options"][0]["id"] == "rent_income"

    offers = db.scalars(select(Offer)).all()
    assert offers and all(o.source == "file" and o.url.startswith("https://") for o in offers)
    # The cashback card is an offer too, but it comes with its own figure, not into the table.
    assert len(activities(db, "offer")) == len([o for o in offers if o.kind != "cashback"])
    assert {a["tool"] for a in activities(db, "calc")} >= {
        "idle.idle_balance",
        "debt.load",
        "cashback.estimate",
    }
    assert [a["finding"]["kind"] for a in activities(db, "tax")] == [
        "rent_undeclared",
        "tuition_refund",
    ]
    assert all(a["rule"]["source"].startswith("https://") for a in activities(db, "tax"))


def test_the_proposals_carry_the_calculators_figures(sardor):
    db, business = sardor
    review(db, business)
    found = {p.kind: p for p in db.scalars(select(Proposal).order_by(Proposal.id))}
    kinds = [p.kind for p in db.scalars(select(Proposal).order_by(Proposal.id))]
    assert kinds == [
        "idle_deposit",
        "subscription_overlap",
        "subscription_overlap",
        "cashback_card",
        "rent_declaration",
        "tuition_refund",
        "goal_loan",
    ]
    assert len(activities(db, "propose")) == len(kinds)

    deposit = found["idle_deposit"]
    assert deposit.action["type"] == "open_deposit"
    assert deposit.action["params"]["amount"] == 2_100_000
    offer = db.get(Offer, deposit.action["params"]["offer_id"])
    # The goal is 18 months away: nothing longer, and the best rate among what is left.
    assert offer.flexible or offer.term_months <= 18
    assert deposit.impact_yearly == 2_100_000 * offer.rate / 100
    assert all(deposit.steps[k] for k in ("analysis", "understanding", "decision", "action"))
    assert f"2{NBSP}100{NBSP}000" in deposit.title

    rent = found["rent_declaration"]
    assert rent.action == {
        "type": "prepare_declaration",
        "params": {"year": 2026, "kind": "rent", "txn_ids": rent.evidence["txn_ids"]},
    }
    assert f"1{NBSP}620{NBSP}000" in rent.steps["decision"]
    assert found["tuition_refund"].impact_yearly == 1_176_000

    loan = found["goal_loan"]
    assert loan.tier == "never"  # the default mandate: Centrix may not start loans
    # Capped by total debt against income: 8 x 14 500 000 less what is already owed.
    assert loan.action["params"]["amount"] == 116_000_000 - 24_880_000


@pytest.mark.parametrize("person", ["sardor", "shirin"])
def test_every_proposal_is_written_in_each_language_at_once(person, request):
    """The screen changes language without the review being made again: a proposal made in
    English reads the same as the one a Russian or an Uzbek review would have made."""
    db, business = request.getfixturevalue(person)
    review(db, business, "en")
    english = list(db.scalars(select(Proposal).order_by(Proposal.id)))
    assert english
    kept = [(p.id, p.status, dict(p.words or {})) for p in english]
    for _pid, _status, words in kept:
        assert set(words) == {"uz", "ru"}
        assert re.search("[а-я]", words["ru"]["title"]) and not re.search(
            "[а-я]", words["uz"]["title"]
        )
    review(db, business, "ru")
    db.expire_all()
    russian = {p.id: p for p in db.scalars(select(Proposal).order_by(Proposal.id))}
    for pid, status, words in kept:
        if status != "proposed":
            continue  # already carried out under the mandate: it stays as it was decided
        again = russian[pid]  # a second review keeps the cards
        assert again.language == "ru"
        assert (again.title, again.steps, again.risks) == (
            words["ru"]["title"],
            words["ru"]["steps"],
            words["ru"]["risks"],
        )


def test_a_second_review_replaces_the_waiting_proposals_and_lists_no_offer_twice(sardor):
    db, business = sardor
    review(db, business)
    offers = len(db.scalars(select(Offer)).all())
    proposals = len(db.scalars(select(Proposal)).all())
    review(db, business, "ru")
    assert len(db.scalars(select(Offer)).all()) == offers
    again = db.scalars(select(Proposal).order_by(Proposal.id)).all()
    assert len(again) == proposals
    assert all(p.language == "ru" for p in again)


def test_a_business_review_shows_the_cash_ahead_and_acts_inside_the_mandate(shirin):
    db, business = shirin
    run = review(db, business)
    assert run.status == "done"
    assert {a["tool"] for a in activities(db, "calc")} >= {
        "tax_business.turnover",
        "cashflow.forecast",
    }
    found = {p.kind: p for p in db.scalars(select(Proposal).order_by(Proposal.id))}
    assert list(found) == ["overdue_receivable", "tax_setaside", "report_pack"]

    reminder = found["overdue_receivable"]
    assert reminder.action["type"] == "send_reminder" and reminder.status == "proposed"
    assert f"3{NBSP}200{NBSP}000" in reminder.title

    # Setting money aside for tax is inside the default mandate: done at once, and said so.
    aside = found["tax_setaside"]
    assert (aside.tier, aside.status) == ("auto", "done")
    assert aside.action["params"]["percent"] == 1
    pot = db.scalars(select(BankAccount).where(BankAccount.kind == "pot")).one()
    assert pot.business_id == business.id
    done = db.scalars(select(Event).where(Event.type == "action.finished")).one().payload
    assert done["status"] == "done"
    assert any(n.get("action_id") == done["action_id"] for n in activities(db, "note"))
