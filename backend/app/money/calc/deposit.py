"""What a deposit would earn, and which published deposit earns the most.

Rounding: interest is rounded DOWN to whole so'm (a bank does not pay a fraction it has not
accrued). `monthly_interest = floor(amount * rate / 100 / 12)`. Without capitalisation
`total_interest = floor(amount * rate / 100 * months / 12)`; with it, interest joins the deposit
every month: `total_interest = floor(amount * ((1 + rate / 1200) ** months - 1))`.
"""

from __future__ import annotations

from decimal import Decimal

from app.money.calc.base import floor
from app.money.rules import need

YEAR = 12


def project(amount: int, rate: float, months: int, capitalised: bool = False) -> dict:
    """Interest on `amount` at `rate` percent a year over `months`."""
    if amount < 0 or months < 0:
        raise ValueError("amount and months must not be negative")
    yearly = Decimal(amount) * Decimal(str(rate)) / Decimal(100)
    monthly_interest = floor(yearly / YEAR)
    if capitalised:
        growth = (1 + Decimal(str(rate)) / Decimal(1200)) ** months
        total_interest = floor(Decimal(amount) * (growth - 1))
    else:
        total_interest = floor(yearly * months / YEAR)
    return {
        "monthly_interest": monthly_interest,
        "total_interest": total_interest,
        "final": amount + total_interest,
    }


def _field(offer, name: str, default=None):
    return offer.get(name, default) if isinstance(offer, dict) else getattr(offer, name, default)


def rank(
    offers, amount: int, need_flexible: bool = False, allow_unverified: bool = False
) -> list[dict]:
    """The deposits `amount` fits, best first: by interest over a year, then by rate.

    An offer whose rate we did not read on the bank's own page is left out unless
    `allow_unverified=True`; it then carries `verified: False` for the label.
    """
    ranked = []
    for offer in offers:
        if _field(offer, "kind", "deposit") != "deposit":
            continue
        verified = bool(_field(offer, "verified", True))
        flexible = bool(_field(offer, "flexible", False))
        top = _field(offer, "max_amount")
        if not verified and not allow_unverified:
            continue
        if need_flexible and not flexible:
            continue
        if amount < (_field(offer, "min_amount", 0) or 0) or (top and amount > top):
            continue
        rate = float(_field(offer, "rate"))
        capitalised = bool(_field(offer, "capitalised", False))
        term = _field(offer, "term_months")
        year = project(amount, rate, YEAR, capitalised)
        as_of = _field(offer, "as_of")
        ranked.append(
            {
                "id": _field(offer, "id"),
                "bank": _field(offer, "bank"),
                "name": _field(offer, "name"),
                "rate": rate,
                "term_months": term,
                "flexible": flexible,
                "capitalised": capitalised,
                "url": _field(offer, "url", ""),
                "as_of": as_of.isoformat() if hasattr(as_of, "isoformat") else as_of,
                "verified": verified,
                "monthly_interest": year["monthly_interest"],
                "yearly_interest": year["total_interest"],
                "term_interest": project(amount, rate, term, capitalised)["total_interest"]
                if term
                else None,
            }
        )
    return sorted(ranked, key=lambda r: (-r["yearly_interest"], -r["rate"], r["bank"], r["name"]))


def guarantee(amount: int, limit: int | None = None, allow_unverified: bool = False) -> dict:
    """Whether `amount` in one bank is inside the state deposit guarantee."""
    if limit is None:
        limit = int(need("deposit_guarantee", allow_unverified))
    return {"covered": amount <= limit, "limit": limit}
