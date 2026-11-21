"""What a cashback card would return on what is paid by card in shops. No DB, no AI."""

from __future__ import annotations

from app.money.calc.base import floor

# Categories bought at a shop's payment terminal (cashback is published for those purchases;
# subscriptions, transfers and bills paid in an app are left out).
IN_STORE = ("groceries", "cafes", "clothes", "health")
_WORDS = ("cashback", "cash back", "keshbek", "kesh-bek", "кешбэк", "кэшбэк", "кешбек", "кэшбек")


def already_paid(rows) -> bool:
    """Whether the statement already shows cashback coming in."""
    return any(
        t.direction == "in" and any(w in f"{t.counterparty} {t.note}".lower() for w in _WORDS)
        for t in rows
    )


def estimate(by_category: list[dict], rate: float) -> dict:
    """`by_category` is `spending.summary(card rows)["by_category"]`; `rate` is the percent
    the card returns. Returns the monthly spend that counts and what comes back."""
    parts = [
        {"category": row["category"], "monthly": row["monthly"]}
        for row in by_category
        if row["category"] in IN_STORE and row["monthly"] > 0
    ]
    eligible = sum(part["monthly"] for part in parts)
    monthly = floor(eligible * rate / 100)
    return {
        "eligible_monthly": eligible,
        "rate": rate,
        "monthly": monthly,
        "yearly": monthly * 12,
        "parts": parts,
    }
