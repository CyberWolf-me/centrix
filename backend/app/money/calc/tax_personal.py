"""A person's own tax duties and reliefs, from the ledger. Rates come from rules/tax_2026.yaml.

Rounding: every tax amount is whole so'm, half a so'm up. Dates: income of year Y is declared
by 1 April of Y+1 and the tax paid by 1 June of Y+1 (the month-day comes from the rules file).
"""

from __future__ import annotations

import re
from decimal import Decimal

from app.money.calc.base import percent_of, rows, whole
from app.money.rules import need

_TUITION = re.compile(
    r"kontrakt|контракт|tuition|universit|университет|institut|институт", re.IGNORECASE
)
_FOREIGN = re.compile(
    r"upwork|payoneer|paypal|wise|swift|fiverr|freelance|фриланс|xorijdan|из-за рубежа",
    re.IGNORECASE,
)


def salary_tax_withheld(net_salary: int, allow_unverified: bool = False) -> dict:
    """The income tax an employer already withheld from a salary paid out as `net_salary`.

    gross = net / (1 - rate); with 12%: gross = net / 0.88, tax = gross - net.
    """
    rate = Decimal(str(need("pit_rate", allow_unverified)))
    gross = whole(Decimal(net_salary) * 100 / (100 - rate))
    return {"net": net_salary, "gross": gross, "tax": gross - net_salary, "rate": float(rate)}


def _dates(year: int, allow_unverified: bool) -> tuple[str, str]:
    declare = need("declaration_deadline", allow_unverified)
    pay = need("declaration_payment_deadline", allow_unverified)
    return f"{year + 1}-{declare}", f"{year + 1}-{pay}"


def rent(rent_year: int, year: int | None = None, allow_unverified: bool = False) -> dict:
    """Tax on rent received in a year: 12% of what was actually received."""
    rate = need("rent_income", allow_unverified)
    result = {"base": rent_year, "rate": float(rate), "tax": whole(percent_of(rent_year, rate))}
    if year is not None:
        result["declare_by"], result["pay_by"] = _dates(year, allow_unverified)
    return result


def tuition_refund(paid: int, withheld_year: int, allow_unverified: bool = False) -> int:
    """Income tax returned for university fees: 12% of the fee, at most the tax withheld."""
    rate = need("tuition_relief", allow_unverified)
    return min(whole(percent_of(paid, rate)), max(0, withheld_year))


def duties(txns, recurring=(), year: int | None = None, allow_unverified: bool = False) -> list:
    """What the ledger says about tax: rent to declare, a tuition refund, income from abroad.

    Works on the rows it is given (one calendar year: `year`, or the year of the last row).
    Findings: `{kind, amount_base, tax, due, ...}`. For `tuition_refund`, `tax` is the money
    that comes back. `recurring` adds the monthly figure for rent that arrives as a series.
    """
    all_rows = rows(txns)
    if not all_rows:
        return []
    year = year or all_rows[-1].date.year
    in_year = [t for t in all_rows if t.date.year == year]
    declare_by, pay_by = _dates(year, allow_unverified)
    findings = []

    rents = [
        t
        for t in in_year
        if t.direction == "in" and (t.category == "rent_income" or t.tax_class == "rent")
    ]
    if rents:
        base = sum(t.amount for t in rents)
        finding = {
            "kind": "rent_undeclared",
            "amount_base": base,
            "tax": rent(base, None, allow_unverified)["tax"],
            "due": declare_by,
            "pay_by": pay_by,
            "rule": "rent_income",
            "months": len({(t.date.year, t.date.month) for t in rents}),
            "txn_ids": [t.id for t in rents if t.id is not None],
        }
        series = [s for s in recurring if s["direction"] == "in" and s["kind"] == "rent"]
        if series:
            monthly = sum(s["amount"] for s in series)
            finding["monthly_base"] = monthly
            finding["monthly_tax"] = rent(monthly, None, allow_unverified)["tax"]
        findings.append(finding)

    fees = [
        t
        for t in in_year
        if t.direction == "out"
        and t.category == "education"
        and _TUITION.search(f"{t.counterparty} {t.note}")
    ]
    if fees:
        paid = sum(t.amount for t in fees)
        withheld = sum(
            salary_tax_withheld(t.amount, allow_unverified)["tax"]
            for t in in_year
            if t.direction == "in" and t.category == "salary"
        )
        findings.append(
            {
                "kind": "tuition_refund",
                "amount_base": paid,
                "tax": tuition_refund(paid, withheld, allow_unverified),
                "due": declare_by,
                "rule": "tuition_relief",
                "withheld": withheld,
                "txn_ids": [t.id for t in fees if t.id is not None],
            }
        )

    abroad = [
        t for t in in_year if t.direction == "in" and _FOREIGN.search(f"{t.counterparty} {t.note}")
    ]
    if abroad:
        base = sum(t.amount for t in abroad)
        findings.append(
            {
                "kind": "foreign_income",
                "amount_base": base,
                "tax": whole(percent_of(base, need("pit_rate", allow_unverified))),
                "due": declare_by,
                "pay_by": pay_by,
                "rule": "pit_rate",
                "txn_ids": [t.id for t in abroad if t.id is not None],
            }
        )
    return findings
