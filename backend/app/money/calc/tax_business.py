"""Taxes of a small business from its ledger: turnover tax, social tax, the regimes side by side.

Figures for the self-employed and sole traders (YaTT) come from rules/tax_2026.yaml; a company's
rates (turnover tax, social tax on payroll) come from the older rules/tax.yaml. A figure marked
`verified: false` raises UnverifiedFigure unless the caller passes `allow_unverified=True`.
Rounding: every tax amount is whole so'm, half a so'm up.
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date

from app.money.calc.base import add_months, month_end, percent_of, rows, whole
from app.money.rules import figure, need
from app.rules import load_tax_rules

REGIMES = ("self_employed", "yatt", "llc")


def turnover(receipts: int, regime: str, allow_unverified: bool = False) -> dict:
    """Turnover tax on `receipts`: 1% up to 1 bn so'm for the self-employed and sole traders.

    Above the threshold the simple rate no longer applies: `tax` is None and `over_threshold`
    is True (another regime has to be worked out, we do not guess).
    """
    if regime not in REGIMES:
        raise ValueError(f"unknown regime '{regime}'")
    if regime == "llc":
        old = load_tax_rules().turnover_tax
        rate = old.rate_company * 100
        return {
            "base": receipts,
            "rate": rate,
            "tax": whole(percent_of(receipts, rate)),
            "threshold": old.ceiling_reading_b.amount,
            "over_threshold": receipts > old.ceiling_reading_b.amount,
            "verified": True,
            "rule": None,
        }
    rule = figure("turnover_tax_small")
    rate = float(need("turnover_tax_small", allow_unverified))
    over = rule.threshold is not None and receipts > rule.threshold
    return {
        "base": receipts,
        "rate": rate,
        "tax": None if over else whole(percent_of(receipts, rate)),
        "threshold": rule.threshold,
        "over_threshold": over,
        "verified": rule.verified,
        "rule": "turnover_tax_small",
    }


def social(regime: str, brv: int, months: int, allow_unverified: bool = False) -> int:
    """The owner's own social tax over `months`.

    Sole trader: 1 BRV for every month. Self-employed: 1 BRV for every started year (voluntary).
    A company pays social tax on its payroll instead, so this is 0 for `llc`.
    """
    if regime == "yatt":
        return whole(float(need("yatt_social_tax", allow_unverified)) * brv * months)
    if regime == "self_employed":
        per_year = float(need("self_employed_social_tax", allow_unverified))
        return whole(per_year * brv * math.ceil(months / 12))
    if regime == "llc":
        return 0
    raise ValueError(f"unknown regime '{regime}'")


def compare(
    receipts_year: int,
    costs_year: int,
    staff: int,
    payroll_year: int | None = None,
    allow_unverified: bool = False,
) -> list[dict]:
    """A year of taxes under each regime: `[{regime, available, lines, total, left}]`.

    `left` is receipts less costs less the taxes. A company's social tax needs the payroll; when
    it is not given the line is None and is not in the total (`complete: False`).
    """
    old = load_tax_rules()
    brv = int(need("brv", allow_unverified))
    result = []
    for regime in REGIMES:
        tax = turnover(receipts_year, regime, allow_unverified)
        lines = [{"key": "turnover_tax", "amount": tax["tax"], "verified": tax["verified"]}]
        available, reason = not tax["over_threshold"], None
        if tax["over_threshold"]:
            reason = "over_threshold"
        if regime == "self_employed":
            if staff > 0:
                available, reason = False, "no_staff_allowed"
            optional = social(regime, brv, 12, allow_unverified)
            lines.append(
                {
                    "key": "social_tax_voluntary",
                    "amount": optional,
                    "verified": False,
                    "extra": True,
                }
            )
        elif regime == "yatt":
            if staff > old.sole_trader.max_employees:
                available, reason = False, "too_many_staff"
            lines.append(
                {
                    "key": "social_tax_own",
                    "amount": social(regime, brv, 12, allow_unverified),
                    "verified": True,
                }
            )
            per_worker = old.social_tax.sole_trader_employee_bhm_per_year * brv
            lines.append(
                {"key": "social_tax_staff", "amount": whole(per_worker * staff), "verified": True}
            )
        else:
            payroll_tax = (
                None
                if payroll_year is None
                else whole(percent_of(payroll_year, old.social_tax.employer_rate * 100))
            )
            lines.append({"key": "social_tax_payroll", "amount": payroll_tax, "verified": True})
        counted = [line for line in lines if not line.get("extra")]
        total = sum(line["amount"] or 0 for line in counted)
        result.append(
            {
                "regime": regime,
                "available": available,
                "reason": reason,
                "lines": lines,
                "total": total,
                "left": receipts_year - costs_year - total,
                "complete": all(line["amount"] is not None for line in counted),
                "verified": all(line["verified"] for line in counted),
            }
        )
    return result


def _period(period) -> tuple[date | None, date | None]:
    """(from, to) of "2026", "2026-11", "2026-Q3", a (from, to) pair, or None for everything."""
    if period is None:
        return None, None
    if isinstance(period, tuple | list):
        return period[0], period[1]
    text = str(period)
    if "-Q" in text:
        year, quarter = text.split("-Q")
        start = date(int(year), 3 * int(quarter) - 2, 1)
        return start, month_end(add_months(start, 2))
    if len(text) == 4:
        return date(int(text), 1, 1), date(int(text), 12, 31)
    start = date(int(text[:4]), int(text[5:7]), 1)
    return start, month_end(start)


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


def report_pack(txns, period=None) -> dict:
    """Income and expense of the period by tax class and category: the figures for a report."""
    start, end = _period(period)
    used = [
        t
        for t in rows(txns)
        if (start is None or t.date >= start) and (end is None or t.date <= end)
    ]

    def table(direction: str) -> list[dict]:
        groups: dict[tuple[str, str], list] = defaultdict(list)
        for t in used:
            if t.direction == direction:
                groups[(t.tax_class or "none", t.category)].append(t)
        return [
            {
                "tax_class": tax_class,
                "category": category,
                "total": sum(t.amount for t in items),
                "count": len(items),
            }
            for (tax_class, category), items in sorted(groups.items())
        ]

    income, expense = table("in"), table("out")

    def total(table_rows: list[dict], tax_class: str | None = None) -> int:
        return sum(r["total"] for r in table_rows if tax_class in (None, r["tax_class"]))

    return {
        "period": {
            "from": _iso(start or (used[0].date if used else None)),
            "to": _iso(end or (used[-1].date if used else None)),
        },
        "income": income,
        "expense": expense,
        "totals": {
            "income": total(income),
            "expense": total(expense),
            "business_income": total(income, "business_income"),
            "business_expense": total(expense, "business_expense"),
            "net": total(income) - total(expense),
        },
    }
