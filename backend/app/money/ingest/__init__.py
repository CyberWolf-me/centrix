"""Getting statement rows into the ledger: read the file, sort the rows, skip what is already in.

`parse_statement` reads CSV, XLSX and PDF; `parse_sms` reads pasted bank messages; `store` writes
the rows as `Txn`, classified, without doubling rows the ledger already has.
"""

from __future__ import annotations

from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Business
from app.money.calc import recurring
from app.money.categories import classify
from app.money.ingest.sms import parse_sms
from app.money.ingest.statement import ParsedRow, StatementUnreadable, parse_statement
from app.money.models import Txn

__all__ = [
    "ParsedRow",
    "StatementUnreadable",
    "mark_recurring",
    "parse_sms",
    "parse_statement",
    "store",
]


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
