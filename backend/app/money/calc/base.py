"""What every calculator shares: one plain row type and small date helpers. No DB, no AI."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, datetime
from decimal import ROUND_FLOOR, ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class Tx:
    """One movement of money as the calculators see it. `amount` is positive whole so'm."""

    date: date
    amount: int
    direction: str  # in | out
    counterparty: str = ""
    note: str = ""
    category: str = "other"
    tax_class: str | None = None
    balance_after: int | None = None
    id: int | None = None


_FIELDS = tuple(Tx.__dataclass_fields__)


def as_date(value) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def tx(row) -> Tx:
    """A Tx from a dict, a dataclass or a database row (anything with these names)."""
    if isinstance(row, Tx):
        return row
    if isinstance(row, dict):
        values = {name: row.get(name) for name in _FIELDS}
    else:
        values = {name: getattr(row, name, None) for name in _FIELDS}
    return Tx(
        date=as_date(values["date"]),
        amount=int(values["amount"]),
        direction=str(values["direction"]),
        counterparty=values["counterparty"] or "",
        note=values["note"] or "",
        category=values["category"] or "other",
        tax_class=values["tax_class"],
        balance_after=values["balance_after"],
        id=values["id"],
    )


def rows(txns) -> list[Tx]:
    """The rows in date order (stable: rows of one day keep their order)."""
    return sorted((tx(t) for t in txns), key=lambda t: t.date)


def month_key(day: date) -> str:
    return f"{day.year:04d}-{day.month:02d}"


def month_end(day: date) -> date:
    return day.replace(day=calendar.monthrange(day.year, day.month)[1])


def add_months(day: date, months: int) -> date:
    """The same day `months` later; the 31st becomes the last day of a shorter month."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return date(year, month + 1, min(day.day, last))


def whole(value) -> int:
    """Whole so'm, half a so'm rounds up."""
    return int(Decimal(str(value)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def floor(value) -> int:
    """Whole so'm, rounded down."""
    return int(Decimal(str(value)).quantize(Decimal(1), rounding=ROUND_FLOOR))


def percent_of(amount: int, percent) -> Decimal:
    """`percent` % of `amount`, exact (no binary rounding surprises)."""
    return Decimal(amount) * Decimal(str(percent)) / Decimal(100)
