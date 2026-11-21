"""What the bank, mandate, proposal and action tests share: a workspace with a card on an
in-memory database, paced steps switched off, and a few short helpers."""

from datetime import date
from types import SimpleNamespace

from app import db as database
from app.config import get_settings
from app.db import Business
from app.events import events_after
from app.money.models import BankAccount, Obligation, Offer, Txn
from app.proposals import service as proposals

CARD = 9_400_000
NBSP = chr(160)


def settings(monkeypatch, tmp_path):
    """No pauses, no threads, files under the test's own folder."""
    monkeypatch.setenv("APP_ACTION_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    monkeypatch.setenv("APP_PACKS_DIR", str(tmp_path / "packs"))
    get_settings.cache_clear()


def world(monkeypatch, tmp_path, kind="personal", lang="en", card=CARD):
    """A generator for a fixture: yields `SimpleNamespace(db, business)`."""
    settings(monkeypatch, tmp_path)
    database.init_engine("sqlite://")
    with database.session() as db:
        business = Business(
            kind=kind, business_type="personal" if kind == "personal" else "bakery", language=lang
        )
        db.add(business)
        db.flush()
        db.add(
            BankAccount(
                business_id=business.id,
                kind="card",
                name="Main card",
                bank="Practice bank",
                balance=card,
                opened_on=date(2026, 9, 1),
            )
        )
        db.commit()
        yield SimpleNamespace(db=db, business=business)
    get_settings.cache_clear()


def add_offer(db, business, kind="deposit", **fields) -> Offer:
    values = {
        "bank": "Hamkorbank",
        "name": "Flexible",
        "rate": 21.0,
        "term_months": 12,
        "min_amount": 500_000,
        "flexible": True,
        "url": "https://example.uz/deposit",
        "as_of": date(2026, 11, 20),
    }
    values.update(fields)
    offer = Offer(business_id=business.id, kind=kind, **values)
    db.add(offer)
    db.commit()
    return offer


def add_txn(db, business, day, amount, direction="out", **fields) -> Txn:
    txn = Txn(business_id=business.id, date=day, amount=amount, direction=direction, **fields)
    db.add(txn)
    db.commit()
    return txn


def add_receivable(db, business, **fields) -> Obligation:
    values = {"kind": "receivable", "counterparty": "Bon! kafe", "amount": 3_200_000}
    values.update(fields)
    owed = Obligation(business_id=business.id, **values)
    db.add(owed)
    db.commit()
    return owed


def propose(db, business, action, kind="idle_deposit", **fields):
    """A proposal as a review would make it, committed."""
    values = {
        "run_id": None,
        "kind": kind,
        "title": "Put idle money to work",
        "steps": {
            "analysis": "The card never dropped below 6 400 000.",
            "understanding": "About 4 000 000 is idle.",
            "decision": "A flexible deposit keeps it reachable.",
            "action": "Open the deposit.",
        },
        "impact_monthly": 70_000,
        "impact_yearly": 840_000,
        "impact_label": "interest",
        "risks": ["The rate can change."],
        "evidence": {"txn_ids": [], "offer_ids": [], "figures": []},
        "confidence": "high",
        "author": "rules",
    }
    values.update(fields)
    proposal = proposals.create(db, business, action=action, **values)
    db.commit()
    return proposal


def events(db, business_id, after=0) -> list[tuple[str, dict]]:
    return [(e.type, e.payload) for e in events_after(db, business_id, after, limit=1000)]


def last_event_id(db, business_id) -> int:
    rows = events_after(db, business_id, 0, limit=1000)
    return rows[-1].id if rows else 0


def balances(db, business_id) -> dict[str, int]:
    """Open accounts by kind (deposits and pots by name)."""
    db.expire_all()
    out = {}
    for account in db.query(BankAccount).filter_by(business_id=business_id, status="open"):
        out["card" if account.kind == "card" else account.name] = account.balance
    return out


def plain(text: str) -> str:
    """Amounts are written with no-break spaces; tests read them with plain ones."""
    return text.replace(NBSP, " ")
