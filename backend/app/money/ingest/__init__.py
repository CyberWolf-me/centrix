"""Getting statement rows into the ledger: read the file, sort the rows, skip what is already in.

`parse_statement` reads CSV, XLSX and PDF; `parse_sms` reads pasted bank messages; `store` writes
the rows as `Txn`, classified, without doubling rows the ledger already has.
"""

from __future__ import annotations

import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Business
from app.money import categories
from app.money.calc import recurring
from app.money.categories import classify
from app.money.ingest.sms import parse_sms
from app.money.ingest.statement import ParsedRow, StatementUnreadable, parse_statement
from app.money.models import Txn
from app.money.rules import plain

__all__ = [
    "ParsedRow",
    "StatementUnreadable",
    "mark_recurring",
    "parse_sms",
    "parse_statement",
    "sort_unknown",
    "store",
]

MAX_ASKED = 60  # kinds of row the model is asked about after one upload
_DIGITS = re.compile(r"\d+")


def _key(row) -> tuple:
    return (row.date, row.amount, row.direction, (row.counterparty or "").strip().lower())


def mark_recurring(db: Session, business_id: str) -> int:
    """Write each monthly series' key on its ledger rows; returns how many series there are."""
    txns = list(
        db.scalars(
            select(Txn)
            .where(Txn.business_id == business_id, Txn.source != "bank")
            .order_by(Txn.date, Txn.id)
        )
    )
    series = recurring.detect(txns)
    keys = {txn_id: item["key"] for item in series for txn_id in item["txn_ids"]}
    for txn in txns:
        txn.recurring_key = keys.get(txn.id)
    return len(series)


def sort_unknown(db: Session, business: Business, lang: str = "uz") -> int:
    """Ask the model about the rows the rules could not sort; returns how many rows it sorted.

    A real statement names shops and companies no dictionary holds. Rows that say the same
    thing (the same counterparty and purpose, whatever the invoice number) are asked about
    once, the commonest first, and only who and what for is sent: never a sum. With no model
    configured, or no answer, the rows stay as they were.
    """
    unknown = list(
        db.scalars(
            select(Txn)
            .where(Txn.business_id == business.id, Txn.needs_review.is_(True))
            .order_by(Txn.id)
        )
    )
    alike: dict[tuple, list[Txn]] = {}
    for txn in unknown:
        key = (txn.direction, plain(txn.counterparty), _DIGITS.sub("", plain(txn.note)))
        alike.setdefault(key, []).append(txn)
    asked = sorted(alike.values(), key=len, reverse=True)[:MAX_ASKED]
    if not asked:
        return 0
    answers = categories.classify_with_model(
        [
            {"id": index, "counterparty": rows[0].counterparty, "note": rows[0].note,
             "direction": rows[0].direction}
            for index, rows in enumerate(asked)
        ],
        lang,
        business.kind,
    )  # fmt: skip
    done = 0
    for answer in answers:
        for txn in asked[answer["id"]]:
            txn.category = answer["category"]
            txn.lane, txn.tax_class = categories._lane_and_tax(
                answer["category"], "business" if business.kind == "business" else "personal",
                txn.direction,
            )  # fmt: skip
            txn.confidence = categories.MODEL_CONFIDENCE
            txn.needs_review = False
            done += 1
    if done:
        db.flush()
        mark_recurring(db, business.id)
        db.commit()
    return done


def store(
    db: Session,
    business: Business,
    rows: list[ParsedRow],
    source: str = "statement",
    account: str = "card",
) -> dict:
    """Insert the rows as classified `Txn` and commit: `{added, skipped, from, to}`.

    A row is the same as one already in the ledger when date, amount, direction and
    counterparty match. Two such rows inside one file are both real (two rides at the same
    price on one day), so the n-th copy is skipped only if the ledger already holds n of them:
    uploading the same statement twice adds nothing.
    """
    existing = Counter(
        _key(txn) for txn in db.scalars(select(Txn).where(Txn.business_id == business.id))
    )
    seen: Counter = Counter()
    fresh = []
    for row in rows:
        seen[_key(row)] += 1
        if seen[_key(row)] > existing[_key(row)]:
            fresh.append(row)
    for row, sorted_as in zip(fresh, classify(fresh, business.kind), strict=True):
        db.add(
            Txn(
                business_id=business.id,
                date=row.date,
                amount=row.amount,
                direction=row.direction,
                counterparty=row.counterparty,
                note=row.note,
                channel=row.channel,
                source=source,
                account=account,
                category=sorted_as.category,
                lane=sorted_as.lane,
                tax_class=sorted_as.tax_class,
                confidence=sorted_as.confidence,
                needs_review=sorted_as.needs_review,
                balance_after=row.balance_after,
                raw=row.raw,
            )
        )
    db.flush()
    mark_recurring(db, business.id)
    db.commit()
    dates = [row.date for row in rows]
    return {
        "added": len(fresh),
        "skipped": len(rows) - len(fresh),
        "from": min(dates).isoformat() if dates else None,
        "to": max(dates).isoformat() if dates else None,
    }
