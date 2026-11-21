"""How heavy the debts are against income, and how much more could be borrowed.

Rounding: the shares (`dsti_*`) are fractions with 4 decimals. Room for a payment is rounded down
to whole so'm; the largest loan is rounded down to a whole 100 000 so'm.
"""

from __future__ import annotations

from app.calc.loan import Schedule, annuity_payment, build_schedule
from app.money.calc.base import floor
from app.money.rules import need

STEP = 100_000


def _total(payments) -> int:
    return int(payments) if isinstance(payments, int | float) else sum(int(p) for p in payments)


def load(
    income_confirmed: int, income_other: int, payments, allow_unverified: bool = False
) -> dict:
    """Debt service to income: monthly loan payments over monthly income.

    `income_confirmed` is income a bank can see proof of (salary); `income_other` is the rest.
    `payments` is the monthly total, or the list of monthly payments.
    """
    cap = float(need("dsti_cap", allow_unverified)) / 100
    paid = _total(payments)
    income_all = income_confirmed + income_other

    def share(income: int) -> float | None:
        return round(paid / income, 4) if income > 0 else None

    def room(income: int) -> int:
        return max(0, floor(income * cap) - paid)

    return {
        "payments": paid,
        "dsti_confirmed": share(income_confirmed),
        "dsti_all": share(income_all),
        "cap": cap,
        "room_payment_confirmed": room(income_confirmed),
        "room_payment_all": room(income_all),
    }


def max_loan(room_payment: int, rate: float, months: int) -> int:
    """The largest annuity loan whose monthly payment fits in `room_payment`.

    `rate` is percent a year. Rounded down to a whole 100 000 so'm.
    """
    if room_payment <= 0 or months <= 0:
        return 0
    payment_per_som = annuity_payment(1.0, rate / 100, months)
    return floor(room_payment / payment_per_som) // STEP * STEP


def dti_cap(income_monthly: int, confirmed: bool, allow_unverified: bool = False) -> int:
    """The most a person may owe in total: 8x monthly income if confirmed, 5x if not."""
    key = "dti_multiple_confirmed" if confirmed else "dti_multiple_unconfirmed"
    return income_monthly * int(need(key, allow_unverified))


def schedule(amount: int, rate: float, months: int) -> Schedule:
    """The annuity schedule of a loan at `rate` percent a year (app.calc.loan does the work)."""
    return build_schedule(amount, rate / 100, months)
