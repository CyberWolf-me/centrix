"""Money that sat on the card untouched.

`idle = max(0, floor((min_balance - cushion) / 100 000) * 100 000)`: the lowest balance of the
window, less a cushion, rounded down to a whole 100 000 so'm. `cushion = outflow_monthly *
cushion_months`, half a so'm up.
"""

from __future__ import annotations

from datetime import date, timedelta

from app.money.calc.base import as_date, rows, whole

STEP = 100_000


def daily_balances(txns) -> list[tuple[date, int]]:
    """The lowest balance of each day, from the rows' `balance_after`.

    Days with no rows carry the last balance forward. Rows without a balance are skipped.
    """
    known = [t for t in rows(txns) if t.balance_after is not None]
    if not known:
        return []
    lowest: dict[date, int] = {}
    closing: dict[date, int] = {}
    for t in known:
        lowest[t.date] = min(lowest.get(t.date, t.balance_after), t.balance_after)
        closing[t.date] = t.balance_after
    series = []
    day, last = known[0].date, known[-1].date
    carried = closing[day]
    while day <= last:
        carried = closing.get(day, carried)
        series.append((day, lowest.get(day, carried)))
        day += timedelta(days=1)
    return series


def idle_balance(daily, outflow_monthly: int, cushion_months: float, window_days: int = 60) -> dict:
    """What could leave the card without it ever having been missed in the window."""
    points = sorted((as_date(day), int(balance)) for day, balance in daily)
    cushion = whole(outflow_monthly * cushion_months)
    if not points:
        return {"min_balance": 0, "min_date": None, "days": 0, "cushion": cushion, "idle": 0}
    start = points[-1][0] - timedelta(days=window_days - 1)
    window = [p for p in points if p[0] >= start]
    min_date, min_balance = min(window, key=lambda p: (p[1], p[0]))
    idle = max(0, (min_balance - cushion) // STEP * STEP)
    return {
        "min_balance": min_balance,
        "min_date": min_date.isoformat(),
        "days": len(window),
        "cushion": cushion,
        "idle": idle,
    }
