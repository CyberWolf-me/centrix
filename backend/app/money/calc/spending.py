"""Where the money went: totals by month, by category and by merchant.

Rounding and averaging, in full:
- A calendar month is "full" when the rows reach within 2 days of both its ends. Monthly averages
  (`income_monthly`, `outflow_monthly`, each category's `monthly`) use the full months only, so a
  half-finished month does not pull them down. With no full month, the rows are scaled from the
  days they cover to a 30-day month.
- Averages are whole so'm, half up. `share` and `savings_rate` are fractions with 3 decimals.
- A refund and one's own top-up are money in but not income: neither counts as income, and
  a refund takes its amount off the spending.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

from app.money.calc.base import Tx, month_end, month_key, rows, whole
from app.money.rules import plain

EDGE_DAYS = 2
NOT_INCOME = ("refund", "own_transfer")


def earned(t: Tx) -> bool:
    """Money in that is income (not a refund, not one's own top-up)."""
    return t.direction == "in" and t.category not in NOT_INCOME


def _window(first: date, last: date, months: int) -> list[date]:
    """First days of the last `months` calendar months that have rows."""
    starts = []
    cursor = last.replace(day=1)
    floor_month = first.replace(day=1)
    while len(starts) < months and cursor >= floor_month:
        starts.append(cursor)
        cursor = (cursor - timedelta(days=1)).replace(day=1)
    return list(reversed(starts))


def summary(txns, months: int = 3) -> dict:
    """Totals of the last `months` calendar months of the ledger."""
    all_rows = rows(txns)
    if not all_rows:
        return {
            "months": [],
            "by_category": [],
            "income_by_category": [],
            "income_monthly": 0,
            "outflow_monthly": 0,
            "savings_rate": 0.0,
            "top_merchants": [],
            "full_months": 0,
        }
    first, last = all_rows[0].date, all_rows[-1].date
    starts = _window(first, last, months)
    used = [t for t in all_rows if t.date >= starts[0]]

    month_rows = []
    for start in starts:
        end = month_end(start)
        inside = [t for t in used if start <= t.date <= end]
        month_rows.append(
            {
                "month": month_key(start),
                "income": sum(t.amount for t in inside if earned(t)),
                "outflow": max(
                    0,
                    sum(t.amount for t in inside if t.direction == "out")
                    - sum(t.amount for t in inside if t.category == "refund"),
                ),
                "full": first <= start + timedelta(days=EDGE_DAYS)
                and last >= end - timedelta(days=EDGE_DAYS),
            }
        )
    for row in month_rows:
        row["net"] = row["income"] - row["outflow"]

    full = {row["month"] for row in month_rows if row["full"]}
    covered_days = (last - max(first, starts[0])).days + 1

    def monthly(items: list[Tx]) -> int:
        if full:
            return whole(sum(t.amount for t in items if month_key(t.date) in full) / len(full))
        return whole(sum(t.amount for t in items) * 30 / covered_days)

    incoming = [t for t in used if earned(t)]
    outgoing = [t for t in used if t.direction == "out"]
    refunds = [t for t in used if t.direction == "in" and t.category == "refund"]
    income_monthly = monthly(incoming)
    outflow_monthly = max(0, monthly(outgoing) - monthly(refunds))

    def by_category(items: list[Tx]) -> list[dict]:
        groups: dict[str, list[Tx]] = defaultdict(list)
        for t in items:
            groups[t.category].append(t)
        grand = sum(t.amount for t in items)
        table = [
            {
                "category": category,
                "total": sum(t.amount for t in group),
                "monthly": monthly(group),
                "share": round(sum(t.amount for t in group) / grand, 3) if grand else 0.0,
                "count": len(group),
            }
            for category, group in groups.items()
        ]
        return sorted(table, key=lambda r: (-r["total"], r["category"]))

    merchants: dict[str, dict] = {}
    for t in outgoing:
        entry = merchants.setdefault(
            plain(t.counterparty) or "-",
            {"counterparty": t.counterparty, "total": 0, "times": 0, "category": t.category},
        )
        entry["total"] += t.amount
        entry["times"] += 1
    top = sorted(merchants.values(), key=lambda m: (-m["total"], m["counterparty"]))[:8]

    return {
        "months": month_rows,
        "by_category": by_category(outgoing),
        "income_by_category": by_category(incoming),
        "income_monthly": income_monthly,
        "outflow_monthly": outflow_monthly,
        "savings_rate": round((income_monthly - outflow_monthly) / income_monthly, 3)
        if income_monthly
        else 0.0,
        "top_merchants": top,
        "full_months": len(full),
    }
