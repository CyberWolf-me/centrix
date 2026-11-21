"""Loan arithmetic and product eligibility.

Pure functions. Money is whole so'm; rates are yearly fractions (0.24 = 24%).
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.rules import LoanProduct, LoanRules, load_loan_rules

Method = Literal["annuity", "differentiated"]
Purpose = Literal["fixed_assets", "working_capital"]
LegalForm = Literal["mchj", "yatt"]
Status = Literal["pass", "fail", "unknown"]


# ---------------------------------------------------------------- schedules


def annuity_payment(amount: float, annual_rate: float, months: int) -> float:
    """Equal monthly payment that repays `amount` over `months`."""
    if months <= 0:
        raise ValueError("months must be positive")
    r = annual_rate / 12
    if r == 0:
        return amount / months
    return amount * r / (1 - (1 + r) ** -months)


class ScheduleRow(BaseModel):
    month: int
    payment: int
    interest: int
    principal: int
    balance: int


class Schedule(BaseModel):
    amount: int
    annual_rate: float
    term_months: int
    grace_months: int
    method: Method
    rows: list[ScheduleRow]
    total_paid: int
    total_interest: int
    # Largest regular monthly payment once principal is being repaid; used for affordability.
    max_payment: int
    # Payment during the grace period (interest only); 0 if there is no grace.
    grace_payment: int
    effective_annual_rate: float


def build_schedule(
    amount: int,
    annual_rate: float,
    term_months: int,
    grace_months: int = 0,
    method: Method = "annuity",
) -> Schedule:
    """Month-by-month repayment plan.

    During the grace period only interest is paid; the principal is then repaid
    over the remaining months.
    """
    if amount <= 0:
        raise ValueError("amount must be positive")
    if term_months <= 0:
        raise ValueError("term_months must be positive")
    if not 0 <= grace_months < term_months:
        raise ValueError("grace_months must be at least 0 and shorter than the term")

    r = annual_rate / 12
    repay_months = term_months - grace_months
    level_payment = round(annuity_payment(amount, annual_rate, repay_months))
    # Whole so'm throughout, as on a bank's schedule: every row adds up
    # (payment = interest + principal) and the last payment clears the balance.
    balance = amount
    rows: list[ScheduleRow] = []

    for month in range(1, term_months + 1):
        interest = round(balance * r)
        if month == term_months:
            principal = balance
        elif month <= grace_months:
            principal = 0
        elif method == "annuity":
            principal = level_payment - interest
        else:
            principal = round(amount / repay_months)
        balance -= principal
        rows.append(
            ScheduleRow(
                month=month,
                payment=principal + interest,
                interest=interest,
                principal=principal,
                balance=balance,
            )
        )

    repaying = rows[grace_months:]
    return Schedule(
        amount=amount,
        annual_rate=annual_rate,
        term_months=term_months,
        grace_months=grace_months,
        method=method,
        rows=rows,
        total_paid=sum(row.payment for row in rows),
        total_interest=sum(row.interest for row in rows),
        # The final payment may differ by a few so'm; it is not the regular one.
        max_payment=max(row.payment for row in repaying[:-1] or repaying),
        grace_payment=rows[0].payment if grace_months else 0,
        effective_annual_rate=(1 + r) ** 12 - 1,
    )


# ---------------------------------------------------------------- eligibility


class LoanRequest(BaseModel):
    amount: int = Field(gt=0)
    term_months: int = Field(gt=0)
    grace_months: int = Field(0, ge=0)
    method: Method = "annuity"
    purpose: Purpose = "fixed_assets"
    legal_form: LegalForm
    business_age_months: int = Field(ge=0)
    collateral_value: int = Field(0, ge=0)
    # Whole cost of the project and the owner's own money in it, if known.
    project_cost: int | None = None
    own_funds: int | None = None
    # Groups the owner belongs to, e.g. ["youth", "women"]; opens programme products.
    audiences: list[Literal["youth", "women", "family"]] = []


class Check(BaseModel):
    code: str
    status: Status
    params: dict[str, int | float | str] = {}


class ProductResult(BaseModel):
    product_id: str
    bank: str
    product: str
    state_programme: bool
    verified: Literal["P", "S"]
    source_url: str
    note: str | None
    eligible: bool  # no failed check (unknown checks do not fail a product)
    checks: list[Check]
    rate_min: float
    rate_max: float | None
    # Payments are computed only when the request fits the product's term and grace.
    payment_at_rate_min: int | None
    payment_at_rate_max: int | None
    total_interest_at_rate_max: int | None


def _for_key(value, key):
    """A rule value may be one number or a table by purpose / legal form."""
    if isinstance(value, dict):
        return value.get(key)
    return value


def _limit_check(code: str, asked: int, limit: int | None, *, at_most: bool) -> Check:
    if limit is None:
        return Check(code=code, status="unknown", params={"asked": asked})
    ok = asked <= limit if at_most else asked >= limit
    return Check(
        code=code, status="pass" if ok else "fail", params={"asked": asked, "limit": limit}
    )


def check_product(req: LoanRequest, product: LoanProduct, rules: LoanRules) -> ProductResult:
    checks: list[Check] = []

    if product.amount_min is not None:
        checks.append(_limit_check("amount_min", req.amount, product.amount_min, at_most=False))
    checks.append(_limit_check("amount_max", req.amount, product.amount_max, at_most=True))

    term_max = _for_key(product.term_max_mo, req.purpose)
    checks.append(_limit_check("term_max", req.term_months, term_max, at_most=True))
    if req.grace_months:
        grace_max = _for_key(product.grace_max_mo, req.purpose)
        checks.append(_limit_check("grace_max", req.grace_months, grace_max, at_most=True))

    age_min = _for_key(product.min_business_age_mo, req.legal_form)
    checks.append(_limit_check("business_age", req.business_age_months, age_min, at_most=False))

    if product.eligible_forms is not None:
        ok = req.legal_form in product.eligible_forms
        checks.append(
            Check(
                code="legal_form", status="pass" if ok else "fail", params={"form": req.legal_form}
            )
        )

    if product.audience != "any":
        ok = product.audience in req.audiences
        checks.append(
            Check(
                code="audience",
                status="pass" if ok else "fail",
                params={"audience": product.audience},
            )
        )

    # Collateral: the part of the loan above the unsecured limit must be covered.
    if product.unsecured:
        checks.append(Check(code="collateral", status="pass", params={"needed": 0}))
    else:
        secured_part = max(req.amount - (product.unsecured_max or 0), 0)
        if secured_part == 0:
            checks.append(Check(code="collateral", status="pass", params={"needed": 0}))
        elif product.collateral_ratio is None:
            typical = round(secured_part * rules.typical.collateral_ratio)
            checks.append(
                Check(
                    code="collateral",
                    status="unknown",
                    params={"typical_needed": typical, "offered": req.collateral_value},
                )
            )
        else:
            needed = round(secured_part * product.collateral_ratio)
            ok = req.collateral_value >= needed
            checks.append(
                Check(
                    code="collateral",
                    status="pass" if ok else "fail",
                    params={"needed": needed, "offered": req.collateral_value},
                )
            )

    if product.min_own_share is not None and req.project_cost and req.own_funds is not None:
        share = req.own_funds / req.project_cost
        ok = share >= product.min_own_share
        checks.append(
            Check(
                code="own_share",
                status="pass" if ok else "fail",
                params={"share": round(share, 3), "min": product.min_own_share},
            )
        )

    fits_schedule = not any(
        c.status == "fail" for c in checks if c.code in ("term_max", "grace_max")
    )
    pay_min = pay_max = interest_max = None
    if fits_schedule:
        top_rate = product.rate_max if product.rate_max is not None else product.rate_min
        low = build_schedule(
            req.amount, product.rate_min, req.term_months, req.grace_months, req.method
        )
        high = build_schedule(req.amount, top_rate, req.term_months, req.grace_months, req.method)
        pay_min, pay_max, interest_max = low.max_payment, high.max_payment, high.total_interest

    return ProductResult(
        product_id=product.id,
        bank=product.bank,
        product=product.product,
        state_programme=product.state_programme,
        verified=product.verified,
        source_url=product.source_url,
        note=product.note,
        eligible=not any(c.status == "fail" for c in checks),
        checks=checks,
        rate_min=product.rate_min,
        rate_max=product.rate_max,
        payment_at_rate_min=pay_min,
        payment_at_rate_max=pay_max,
        total_interest_at_rate_max=interest_max,
    )


class LoanOptions(BaseModel):
    rules_version: str
    typical_collateral_needed: int
    typical_min_own_share: float
    results: list[ProductResult]  # eligible first, then by lowest rate


def loan_options(req: LoanRequest, rules: LoanRules | None = None) -> LoanOptions:
    """Every product checked against the request, eligible ones first."""
    rules = rules or load_loan_rules()
    results = [check_product(req, p, rules) for p in rules.products]
    results.sort(key=lambda r: (not r.eligible, r.rate_min))
    return LoanOptions(
        rules_version=rules.version,
        typical_collateral_needed=round(req.amount * rules.typical.collateral_ratio),
        typical_min_own_share=rules.typical.min_own_share,
        results=results,
    )
