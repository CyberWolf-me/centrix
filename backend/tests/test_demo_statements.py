"""The statement files in `demo-statements/` (scripts/make_uploads.py): each is laid out the way
a bank or a payment app really exports, and the reader must get every row of every one."""

import json
from pathlib import Path

import pytest

from app import db
from app.db import Business
from app.money import categories, ingest
from app.money.categories import classify
from app.money.ingest.statement import parse_statement
from app.money.models import Txn

FOLDER = Path(__file__).resolve().parents[2] / "demo-statements"
MANIFEST = json.loads((FOLDER / "manifest.json").read_text(encoding="utf-8"))


@pytest.fixture
def session():
    db.init_engine("sqlite://")
    with db.session() as s:
        yield s


def workspace(session, kind="personal"):
    business = Business(business_type=kind, kind=kind, language="uz")
    session.add(business)
    session.flush()
    return business


@pytest.mark.parametrize("name", sorted(MANIFEST))
def test_every_row_of_the_file_is_read_and_adds_up(name):
    want = MANIFEST[name]
    rows = parse_statement(name, (FOLDER / name).read_bytes())
    assert len(rows) == want["rows"]  # title blocks, totals and cancelled payments left out
    assert sum(r.amount for r in rows if r.direction == "in") == want["money_in"]
    assert sum(r.amount for r in rows if r.direction == "out") == want["money_out"]
    assert (rows[0].date.isoformat(), rows[-1].date.isoformat()) == (want["first"], want["last"])
    assert all(r.counterparty for r in rows)


@pytest.mark.parametrize("name", sorted(MANIFEST))
def test_the_rules_alone_sort_nearly_every_row(name):
    want = MANIFEST[name]
    rows = parse_statement(name, (FOLDER / name).read_bytes())
    sorted_as = classify(rows, want["kind"])
    unknown = [r.counterparty for r, c in zip(rows, sorted_as, strict=True) if c.needs_review]
    assert len(unknown) <= 0.05 * len(rows), sorted(set(unknown))
    found = {c.category for c in sorted_as}
    if want["kind"] == "business":
        assert "sales" in found
        if want.get("regime") != "self_employed":
            assert {"supplies", "wages", "rent_paid", "taxes"} <= found
    else:
        assert {"salary", "groceries", "subscriptions"} <= found


def test_what_the_rules_do_not_know_is_asked_once_per_kind_of_row(session, monkeypatch):
    business = workspace(session, "business")
    name = "business-self-employed-uz.xlsx"
    ingest.store(session, business, parse_statement(name, (FOLDER / name).read_bytes()))
    before = session.query(Txn).filter_by(business_id=business.id, needs_review=True).all()
    assert len({t.counterparty for t in before}) == 1 and len(before) == 2  # the print shop
    asked = []

    def answer(rows, lang, kind):
        asked.append((rows, lang, kind))
        return [{"id": rows[0]["id"], "category": "supplies", "reason": "surat chop etish"}]

    monkeypatch.setattr(categories, "classify_with_model", answer)
    assert ingest.sort_unknown(session, business, "uz") == 2
    ((rows, lang, kind),) = asked
    assert (len(rows), lang, kind) == (1, "uz", "business")  # two rows that say the same thing
    assert "amount" not in rows[0]  # who and what for, never a sum
    for txn in before:
        assert (txn.category, txn.lane, txn.needs_review) == ("supplies", "business", False)
    assert ingest.sort_unknown(session, business, "uz") == 0  # nothing left to ask about


def test_a_subscription_is_called_by_its_own_name_not_by_the_bank_s_words():
    from app.money.calc.recurring import service_name
    from app.money.rules import load_merchants

    catalog = load_merchants()
    for written, name in (
        ("Оплата услуг: YouTube Premium", "YouTube Premium"),
        ("NETFLIX.COM", "Netflix"),
        ("YANDEX PLUS", "Yandex Plus"),
        ("Payment: Apple Music", "Apple Music"),
        ("Spotify", "Spotify"),
    ):
        assert service_name(written, catalog.match(written, "out")) == name
