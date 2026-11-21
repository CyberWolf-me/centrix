"""The ledger by voice: only what was said is kept, and nothing is saved before confirming."""

from datetime import date

import pytest
from sqlalchemy import select

from app import db as database
from app.db import Business, Event
from app.ledger import entries
from app.money.models import Obligation, Txn

TODAY = date(2026, 11, 21)


@pytest.fixture
def session():
    database.init_engine("sqlite://")
    with database.session() as db:
        yield db


def workspace(db, kind="personal"):
    business = Business(business_type=kind, kind=kind, language="en")
    db.add(business)
    db.commit()
    return business


def spoken(value, heard):
    return {"value": value, "heard": heard}


def test_an_amount_that_was_not_said_is_dropped():
    said = "Bozorda 340 ming naqd sarfladim"
    raw = {
        "entries": [
            {
                "kind": "expense",
                "amount": spoken(340000, "340 ming"),
                "channel": "cash",
                "category": "groceries",
                "what": "bozor",
            },
            {"kind": "expense", "amount": spoken(50000, "50 ming"), "category": "transport"},
            {"kind": "expense", "amount": {"value": 70000}, "category": "cafes"},
        ],
        "question": None,
    }
    found, question = entries.check(raw, said, "personal", TODAY)
    kept = [(e["amount"], e["channel"], e["category"]) for e in found]
    assert kept == [(340000, "cash", "groceries")]
    assert found[0]["date"] == "2026-11-21" and question == ""


def test_kinds_categories_and_channels_outside_the_lists_are_made_safe():
    said = "paid Akmal 900 thousand for flour by crypto"
    raw = {
        "entries": [
            {
                "kind": "expense",
                "amount": spoken(900000, "900 thousand"),
                "counterparty": "Akmal",
                "category": "weapons",
                "channel": "crypto",
            },
            {"kind": "gift", "amount": spoken(900000, "900 thousand")},
        ]
    }
    found, _ = entries.check(raw, said, "business", TODAY)
    assert len(found) == 1
    assert found[0]["category"] == "other" and found[0]["channel"] is None
    assert found[0]["counterparty"] == "Akmal"


def test_a_cash_part_must_be_said_and_smaller_than_the_whole():
    said = "Bugun 2 million 400 mingga sotdim, 600 mingi naqd"
    sale = {
        "kind": "income",
        "amount": spoken(2400000, "2 million 400 mingga"),
        "category": "sales",
    }
    good = {"entries": [{**sale, "cash_part": spoken(600000, "600 mingi")}]}
    found, _ = entries.check(good, said, "business", TODAY)
    assert found[0]["cash_part"] == 600000
    too_big = {"entries": [{**sale, "cash_part": spoken(9000000, "600 mingi")}]}
    found, _ = entries.check(too_big, said, "business", TODAY)
    assert found[0]["cash_part"] is None


def test_a_debt_keeps_its_due_date_and_a_question_must_have_been_asked():
    said = "I lent Sardor 2 million, he pays back on the 15th. Can I afford a new phone?"
    raw = {
        "entries": [
            {
                "kind": "lent",
                "amount": spoken(2000000, "2 million"),
                "counterparty": "Sardor",
                "due": "2026-12-15",
                "category": "family",
            }
        ],
        "question": "Can I afford a new phone?",
    }
    found, question = entries.check(raw, said, "personal", TODAY)
    assert found[0]["due"] == "2026-12-15" and found[0]["kind"] == "lent"
    assert question == "Can I afford a new phone?"
    invented = {"entries": [], "question": "Should I buy gold?"}
    assert entries.check(invented, said, "personal", TODAY)[1] == ""


def test_read_uses_the_model_once_and_builds_the_confirmation(monkeypatch):
    said = "Заплатила Акмалу за муку 900 тысяч"
    answer = {
        "entries": [
            {
                "kind": "expense",
                "amount": spoken(900000, "900 тысяч"),
                "counterparty": "Акмал",
                "what": "мука",
                "category": "supplies",
            }
        ],
        "question": None,
    }
    monkeypatch.setattr(entries, "ask_json", lambda system, text: answer)
    out = entries.read(said, "business", "ru", TODAY)
    assert out["entries"][0]["amount"] == 900000
    assert "900" in out["say"] and "Акмал" in out["say"] and out["say"].endswith("Записать?")
    assert entries.read("   ", "business", "ru", TODAY)["entries"] == []


def test_confirm_saves_a_split_sale_and_tells_the_browser(session):
    business = workspace(session, "business")
    sale = {
        "kind": "income",
        "amount": 2400000,
        "cash_part": 600000,
        "category": "sales",
        "date": "2026-11-21",
        "heard": "2 million 400 mingga",
    }
    saved = entries.confirm(session, business, [sale], TODAY)
    rows = session.scalars(select(Txn).order_by(Txn.id)).all()
    assert [(r.amount, r.channel, r.direction, r.lane) for r in rows] == [
        (600000, "cash", "in", "business"),
        (1800000, "card", "in", "business"),
    ]
    assert len(saved) == 2 and all(r.source == "voice" for r in rows)
    events = session.scalars(select(Event).where(Event.type == "ledger.entry_added")).all()
    assert len(events) == 2


def test_confirm_saves_a_debt_as_an_obligation_and_refuses_bad_amounts(session):
    business = workspace(session)
    saved = entries.confirm(
        session,
        business,
        [
            {"kind": "lent", "amount": 2000000, "counterparty": "Sardor", "due": "2026-12-15"},
            {"kind": "expense", "amount": -5},
            {"kind": "expense", "amount": "340000"},
        ],
        TODAY,
    )
    assert [s["type"] for s in saved] == ["obligation"]
    row = session.scalars(select(Obligation)).one()
    assert (row.kind, row.amount, row.counterparty) == ("lent", 2000000, "Sardor")
    assert row.due == date(2026, 12, 15)
    assert session.scalars(select(Txn)).all() == []
