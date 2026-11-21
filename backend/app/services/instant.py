"""The instant layer: from a business type and a few owner inputs to all the numbers.

No AI is involved. Defaults come from rules/benchmarks.yaml and are meant to be
edited by the owner; results come from the calculators.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.calc.loan import LoanRequest, Purpose, loan_options
from app.calc.model import (
    Assumptions,
    CustomersPerDay,
    LoanTerms,
    StartupItem,
    build_model,
    tax_input,
)
from app.calc.tax import LegalForm, compare_regimes
from app.rules import BusinessType, load_benchmarks, load_tax_rules
from app.rules.profile import ROUGH_SOURCE, TypeProfile, resolve

Audience = Literal["youth", "women", "family"]


class Inputs(BaseModel):
    """Everything the calculators need for one business."""

    assumptions: Assumptions
    business_age_months: int = Field(0, ge=0)
    collateral_value: int = Field(0, ge=0)
    loan_purpose: Purpose = "fixed_assets"
    audiences: list[Audience] = []


def today() -> date:
    return date.today()


def default_inputs(
    business_type: str | BusinessType,
    *,
    legal_form: LegalForm | None = None,
    own_funds: int = 0,
    loan_amount: int = 0,
    business_age_months: int = 0,
    collateral_value: int = 0,
    on_date: date | None = None,
) -> Inputs:
    """First set of assumptions for a business type (a key, or a resolved profile such as a
    custom kind's). Every value is an editable estimate."""
    bench = load_benchmarks()
    t = resolve(business_type)
    if t is None:
        raise KeyError(business_type)
    d = bench.defaults

    fixed = t.fixed_costs_month[1]
    payroll = round(fixed * d.fixed_cost_split.payroll)
    rent = round(fixed * d.fixed_cost_split.rent)
    other = fixed - payroll - rent
    employees = max(1, round(payroll / d.monthly_wage))

    if legal_form is None:
        # A sole trader pays far less tax but may employ only a few people.
        max_staff = load_tax_rules().sole_trader.max_employees
        legal_form = "yatt" if employees <= max_staff else "mchj"

    # Start-up costs: what the owner plans to put in, or the typical figure if they gave none.
    startup_total = own_funds + loan_amount
    if startup_total == 0 and t.startup_cost:
        startup_total = (t.startup_cost.low + t.startup_cost.high) // 2
    startup = [StartupItem(item="startup_total", amount=startup_total)] if startup_total else []

    loan = None
    if loan_amount:
        loan = LoanTerms(
            amount=loan_amount, annual_rate=d.loan_rate, term_months=d.loan_term_months
        )

    # A cautious start: a new business is assumed to sit at the low end of the typical
    # range, with the typical day as its good case. The owner replaces these with real figures.
    low, mid, _high = t.customers_per_day
    return Inputs(
        assumptions=Assumptions(
            legal_form=legal_form,
            activity=t.activity,
            on_date=on_date or today(),
            avg_check=t.avg_check[0],
            customers_per_day=CustomersPerDay(bad=round(low * 0.6), expected=low, good=mid),
            open_days_per_month=t.open_days_per_month,
            cogs_share=round(1 - t.gross_margin, 4),
            monthly_payroll=payroll,
            employees=employees,
            monthly_rent=rent,
            monthly_other_costs=other,
            startup_costs=startup,
            own_funds=own_funds,
            loan=loan,
        ),
        business_age_months=business_age_months,
        collateral_value=collateral_value,
    )


def compute_results(inputs: Inputs, business_type: str | BusinessType | None = None) -> dict:
    """Run every calculator and return one JSON-ready result."""
    a = inputs.assumptions
    model = build_model(a)
    expected = model.scenario("expected")

    # Tax for both legal forms at the expected level of sales, so the owner can
    # see what registering as a sole trader or as a company would cost.
    tax = {
        form: compare_regimes(
            tax_input(a.model_copy(update={"legal_form": form}), expected.annual_sales)
        ).model_dump(mode="json")
        for form in ("yatt", "mchj")
    }

    bench = load_benchmarks()
    funding = model.funding
    loans = None
    if a.loan:
        request = LoanRequest(
            amount=a.loan.amount,
            term_months=a.loan.term_months,
            grace_months=a.loan.grace_months,
            method=a.loan.method,
            purpose=inputs.loan_purpose,
            legal_form=a.legal_form,
            business_age_months=inputs.business_age_months,
            collateral_value=inputs.collateral_value,
            project_cost=funding.startup_total or None,
            own_funds=a.own_funds,
            audiences=inputs.audiences,
        )
        loans = loan_options(request).model_dump(mode="json")
    elif funding.gap > 0:
        # No loan, but the owner's money does not cover the start: the banks that would lend
        # the missing part, as options. The profit figures stay without a loan payment.
        request = LoanRequest(
            amount=funding.gap,
            term_months=bench.defaults.loan_term_months,
            purpose=inputs.loan_purpose,
            legal_form=a.legal_form,
            business_age_months=inputs.business_age_months,
            collateral_value=inputs.collateral_value,
            project_cost=funding.startup_total or None,
            own_funds=a.own_funds,
            audiences=inputs.audiences,
        )
        loans = {
            **loan_options(request).model_dump(mode="json"),
            "for_gap": True,
            "gap": funding.gap,
        }

    # What it takes to start against what the owner has; `annual_rate` and `term_months` are
    # the terms a loan for the gap would start from.
    needed = {
        "startup_total": funding.startup_total,
        "own_funds": funding.own_funds,
        "loan_amount": funding.loan_amount,
        "gap": funding.gap,
        "enough": funding.startup_total > 0 and funding.own_funds >= funding.startup_total,
        "annual_rate": bench.defaults.loan_rate,
        "term_months": bench.defaults.loan_term_months,
    }

    benchmark = None
    t = resolve(business_type)
    if isinstance(t, TypeProfile) and t.rough:
        # A kind we have no figures for: the rough average of similar types, said as such.
        benchmark = {
            "confidence": "rough",
            "source": ROUGH_SOURCE,
            "rough": True,
            "activity": t.activity,
            "customers_per_day": list(t.customers_per_day),
            "avg_check": list(t.avg_check),
            "startup_cost": t.startup_cost.model_dump() if t.startup_cost else None,
        }
    elif t is not None:
        benchmark = {
            "confidence": bench.confidence,
            "source": bench.source,
            "customers_per_day": list(t.customers_per_day),
            "avg_check": list(t.avg_check),
            "startup_cost": t.startup_cost.model_dump() if t.startup_cost else None,
        }

    return {
        "model": model.model_dump(mode="json"),
        "tax": tax,
        "loans": loans,
        "needed": needed,
        "benchmark": benchmark,
    }


def collect_numbers(value, into: set[float] | None = None) -> set[float]:
    """Every number inside a JSON-like value.

    These are the figures the AI is allowed to quote: the owner's inputs and
    the calculator results.
    """
    into = set() if into is None else into
    if isinstance(value, bool) or value is None:
        return into
    if isinstance(value, (int, float)):
        into.add(float(value))
    elif isinstance(value, dict):
        for item in value.values():
            collect_numbers(item, into)
    elif isinstance(value, (list, tuple)):
        for item in value:
            collect_numbers(item, into)
    return into
