"""The three sample workspaces: a salaried person (sardor), a small confectionery run by a
sole trader with staff (shirin) and a self-employed English tutor (aziza).

Their statements are frozen in this folder (built once by `scripts/make_personas.py`) and are
never rebuilt at run time. Loading one into a workspace goes through the same doors as a real
upload: the rows are sorted by the classifier, nothing is labelled by hand.
"""

from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import Business, InputSet
from app.lang import pick
from app.money import ingest
from app.money.ingest.statement import ParsedRow
from app.money.models import BankAccount, Obligation

FOLDER = Path(__file__).parent
SAMPLES = FOLDER / "samples"
PERSONAS = ("sardor", "shirin", "aziza")

_BANK = ("Amaliyot banki", "Учебный банк", "Practice bank")
_CARD = ("Asosiy karta", "Основная карта", "Main card")
_TITLES = {
    "sardor": ("Shaxsiy karta ko'chirmasi", "Выписка по личной карте", "Personal card statement"),
    "shirin": (
        "Biznes hisobi ko'chirmasi",
        "Выписка по счёту бизнеса",
        "Business account statement",
    ),
    "aziza": (
        "O'zini o'zi band qilgan: karta ko'chirmasi",
        "Самозанятая: выписка по карте",
        "Self-employed: card statement",
    ),
}


@lru_cache
def load(persona: str) -> dict:
    """The frozen persona file as data."""
    if persona not in PERSONAS:
        raise KeyError(f"no sample workspace called '{persona}'")
    return json.loads((FOLDER / f"{persona}.json").read_text(encoding="utf-8"))


def rows(persona: str, account: str = "card") -> list[ParsedRow]:
    """The persona's rows of one account (`card`: the statement; `cash`: told by voice)."""
    return [
        ParsedRow(
            date=date.fromisoformat(t["date"]),
            amount=t["amount"],
            direction=t["direction"],
            counterparty=t["counterparty"],
            note=t["note"],
            balance_after=t["balance_after"],
            channel=t["channel"],
            raw={"time": t["time"]},
        )
        for t in load(persona)["transactions"]
        if t.get("account", "card") == account
    ]


def samples(lang: str | None = None) -> list[dict]:
    """The downloadable sample statements: `[{persona, format, filename, title, path}]`."""
    found = []
    for persona in PERSONAS:
        for extension in ("csv", "xlsx"):
            path = SAMPLES / f"{persona}-statement.{extension}"
            if path.exists():
                found.append(
                    {
                        "persona": persona,
                        "kind": load(persona)["kind"],
                        "format": extension,
                        "filename": path.name,
                        "title": pick(lang, *_TITLES[persona]),
                        "path": str(path),
                    }
                )
    return found


def seed(db: Session, business: Business, persona: str) -> dict:
    """Fill a workspace with a persona: profile, ledger, obligations and the card.

    The card's balance is the statement's closing balance. Returns what `ingest.store` returns.
    """
    data = load(persona)
    version = db.scalar(
        select(func.max(InputSet.version)).where(InputSet.business_id == business.id)
    )
    db.add(
        InputSet(
            business_id=business.id,
            version=(version or 0) + 1,
            source="owner",
            data=dict(data["profile"]),
        )
    )
    result = ingest.store(db, business, rows(persona, "card"), "statement", "card")
    cash = rows(persona, "cash")
    if cash:
        ingest.store(db, business, cash, "voice", "cash")
    for item in data["obligations"]:
        db.add(
            Obligation(
                business_id=business.id,
                kind=item["kind"],
                counterparty=item["counterparty"],
                amount=item["amount"],
                monthly=item.get("monthly"),
                due=date.fromisoformat(item["due"]) if item.get("due") else None,
                months_left=item.get("months_left"),
                source="statement",
                note=item.get("note", ""),
            )
        )
    db.add(
        BankAccount(
            business_id=business.id,
            kind="card",
            name=pick(business.language, *_CARD),
            bank=pick(business.language, *_BANK),
            balance=data["closing_balance"],
            opened_on=date.fromisoformat(data["period"]["to"]),
            meta={"mask": data["card"], "persona": persona},
        )
    )
    db.commit()
    return result
