"""The next weeks of the account, day by day, and the days it would run short.

Each day the balance moves by the average daily income and spending (whole so'm; the caller
leaves the monthly series out of these averages), then by the events of the day: every monthly
series on its next date, and every dated obligation. Money owed TO us counts only if its due date
is still ahead; an overdue receivable is not relied on. A gap is a run of days below zero.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.money.calc.base import add_months, as_date

_INFLOW = {"receivable", "lent"}
_OUTFLOW = {"payable", "borrowed", "gap"}


def _get(item, name: str, default=None):
    return item.get(name, default) if isinstance(item, dict) else getattr(item, name, default)


def _events(recurring, obligations, start: date, end: date) -> dict[date, list[dict]]:
    events: dict[date, list[dict]] = {}

    def add(day: date, label: str, amount: int, kind: str) -> None:
        events.setdefault(day, []).append({"label": label, "amount": amount, "kind": kind})

    for series in recurring:
        day = as_date(_get(series, "next_date"))
        while day <= start:  # a date already behind us: the next one after it
            day = add_months(day, 1)
        while day <= end:
            sign = 1 if _get(series, "direction") == "in" else -1
            add(day, _get(series, "counterparty"), sign * _get(series, "amount"), "recurring")
            day = add_months(day, 1)
    for item in obligations:
        due, kind = _get(item, "due"), _get(item, "kind")
        if due is None or _get(item, "status", "open") != "open":
            continue
        due = as_date(due)
        if not start < due <= end:
            continue
        if kind in _INFLOW:
            add(due, _get(item, "counterparty"), _get(item, "amount"), kind)
        elif kind in _OUTFLOW:
            add(due, _get(item, "counterparty"), -_get(item, "amount"), kind)
    return events


def forecast(
    balance: int,
    recurring,
    obligations,
    avg_daily_in: int,
    avg_daily_out: int,
    days: int = 30,
    start: date | None = None,
) -> dict:
    """`{days: [{date, balance, events}], gaps: [{date, short_by, cause}]}` from `start`."""
    start = as_date(start) if start else date.today()
    end = start + timedelta(days=days)
    events = _events(recurring, obligations, start, end)
    table, gaps = [], []
    open_gap: dict | None = None
    for offset in range(1, days + 1):
        day = start + timedelta(days=offset)
        today = events.get(day, [])
        balance += avg_daily_in - avg_daily_out + sum(e["amount"] for e in today)
        table.append({"date": day.isoformat(), "balance": balance, "events": today})
        if balance >= 0:
            open_gap = None
            continue
        if open_gap is None:
            biggest = min(today, key=lambda e: e["amount"], default=None)
            cause = biggest["label"] if biggest and biggest["amount"] < 0 else "daily"
            open_gap = {"date": day.isoformat(), "short_by": -balance, "cause": cause}
            gaps.append(open_gap)
        open_gap["short_by"] = max(open_gap["short_by"], -balance)
    return {"days": table, "gaps": gaps}
