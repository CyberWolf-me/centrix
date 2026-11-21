"""Financial model of a small business: scenarios, break-even, funding.

Pure functions built on the tax and loan calculators. Money is whole so'm.
"""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

from app.calc.loan import Method, Schedule, build_schedule
from app.calc.tax import Activity, LegalForm, Notice, RegimeCode, TaxInput, compare_regimes
from app.rules import TaxRules, load_tax_rules

ScenarioName = Literal["bad", "expected", "good"]
SCENARIOS: tuple[ScenarioName, ...] = ("bad", "expected", "good")


class CustomersPerDay(BaseModel):
    bad: float = Field(ge=0)
    expected: float = Field(ge=0)
    good: float = Field(ge=0)


class StartupItem(BaseModel):
    item: str
    amount: int = Field(ge=0)


class LoanTerms(BaseModel):
    amount: int = Field(gt=0)
    annual_rate: float = Field(ge=0)
    term_months: int = Field(gt=0)
    grace_months: int = Field(0, ge=0)
    method: Method = "annuity"


class Assumptions(BaseModel):
    """Everything the owner (or a default) says about the business."""

    legal_form: LegalForm
    activity: Activity
    on_date: date
    # "auto" picks the cheapest regime the business may use.
    tax_regime: RegimeCode | Literal["auto"] = "auto"

    avg_check: int = Field(gt=0)
    customers_per_day: CustomersPerDay
    open_days_per_month: int = Field(30, gt=0, le=31)
    # Cost of goods or ingredients as a share of sales.
    cogs_share: float = Field(ge=0, lt=1)
    purchases_share_from_vat_payers: float = Field(0.0, ge=0, le=1)

    monthly_payroll: int = Field(0, ge=0)
    employees: int = Field(0, ge=0)
    young_worker_monthly_payroll: int = Field(0, ge=0)
    monthly_rent: int = Field(0, ge=0)
    monthly_other_costs: int = Field(0, ge=0)

    startup_costs: list[StartupItem] = []
    own_funds: int = Field(0, ge=0)
    loan: LoanTerms | None = None


class ScenarioResult(BaseModel):
    name: ScenarioName
    customers_per_day: float
    tax_regime: RegimeCode
    # Monthly figures
    sales: int
    cost_of_goods: int
    payroll: int
    rent_and_other: int
    taxes: int  # all business taxes including social tax, yearly total / 12
    profit_before_loan: int
    loan_payment: int
    profit_after_loan: int
    # Profit before the loan payment divided by the loan payment; None without a loan.
    payment_cover: float | None
    annual_sales: int
    annual_taxes: int


class Funding(BaseModel):
    startup_total: int
    own_funds: int
    loan_amount: int
    # Start-up costs not covered by own money plus the loan (0 if covered).
    gap: int
    own_share: float | None


class ModelResult(BaseModel):
    rules_version: str
    scenarios: list[ScenarioResult]
    break_even_customers_per_day: float | None
    break_even_with_loan_customers_per_day: float | None
    funding: Funding
    loan_schedule: Schedule | None
    # Months of expected-scenario profit (before loan payments) needed to earn
    # back the start-up costs; None if that profit is not positive.
    payback_months: float | None
    warnings: list[Notice]

    def scenario(self, name: ScenarioName) -> ScenarioResult:
        return next(s for s in self.scenarios if s.name == name)


def tax_input(a: Assumptions, annual_sales: int) -> TaxInput:
    return TaxInput(
        legal_form=a.legal_form,
        activity=a.activity,
        on_date=a.on_date,
        annual_sales=annual_sales,
        annual_payroll=a.monthly_payroll * 12,
        employees=a.employees,
        young_worker_payroll=a.young_worker_monthly_payroll * 12,
        annual_purchases=round(annual_sales * a.cogs_share),
        purchases_share_from_vat_payers=a.purchases_share_from_vat_payers,
        annual_other_costs=(a.monthly_rent + a.monthly_other_costs) * 12,
    )


def _annual_taxes(a: Assumptions, annual_sales: int, rules: TaxRules) -> tuple[RegimeCode, int]:
    """Regime used and yearly tax. A fixed regime is kept while it is available."""
    comparison = compare_regimes(tax_input(a, annual_sales), rules)
    if a.tax_regime != "auto":
        chosen = comparison.regime(a.tax_regime)
        if chosen.available:
            return chosen.regime, chosen.total
    code = comparison.cheapest or "general"
    return code, comparison.regime(code).total


def _monthly_profit(a: Assumptions, customers_per_day: float, rules: TaxRules) -> float:
    """Profit per month before any loan payment."""
    annual_sales = customers_per_day * a.avg_check * a.open_days_per_month * 12
    _, taxes = _annual_taxes(a, round(annual_sales), rules)
    costs = (
        annual_sales * a.cogs_share
        + (a.monthly_payroll + a.monthly_rent + a.monthly_other_costs) * 12
        + taxes
    )
    return (annual_sales - costs) / 12


def _break_even(a: Assumptions, target_profit: float, rules: TaxRules) -> float | None:
    """Fewest customers a day at which monthly profit reaches `target_profit`.

    Found by bisection, because tax can change shape with sales.
    """
    low, high = 0.0, 1.0
    while _monthly_profit(a, high, rules) < target_profit:
        high *= 2
        if high > 1_000_000:
            return None
    for _ in range(60):
        mid = (low + high) / 2
        if _monthly_profit(a, mid, rules) >= target_profit:
            high = mid
        else:
            low = mid
    return round(high, 1)


def build_model(a: Assumptions, rules: TaxRules | None = None) -> ModelResult:
    rules = rules or load_tax_rules()
    warnings: list[Notice] = []

    schedule = None
    loan_payment = 0
    if a.loan:
        schedule = build_schedule(
            a.loan.amount,
            a.loan.annual_rate,
            a.loan.term_months,
            a.loan.grace_months,
            a.loan.method,
        )
        loan_payment = schedule.max_payment

    scenarios: list[ScenarioResult] = []
    for name in SCENARIOS:
        customers = getattr(a.customers_per_day, name)
        sales = round(customers * a.avg_check * a.open_days_per_month)
        annual_sales = sales * 12
        regime, annual_taxes = _annual_taxes(a, annual_sales, rules)
        if a.tax_regime not in ("auto", regime):
            warnings.append(
                Notice(code="chosen_regime_unavailable", params={"scenario": name, "used": regime})
            )
        cogs = round(sales * a.cogs_share)
        taxes = round(annual_taxes / 12)
        rent_and_other = a.monthly_rent + a.monthly_other_costs
        profit = sales - cogs - a.monthly_payroll - rent_and_other - taxes
        scenarios.append(
            ScenarioResult(
                name=name,
                customers_per_day=customers,
                tax_regime=regime,
                sales=sales,
                cost_of_goods=cogs,
                payroll=a.monthly_payroll,
                rent_and_other=rent_and_other,
                taxes=taxes,
                profit_before_loan=profit,
                loan_payment=loan_payment,
                profit_after_loan=profit - loan_payment,
                payment_cover=round(profit / loan_payment, 2) if loan_payment else None,
                annual_sales=annual_sales,
                annual_taxes=annual_taxes,
            )
        )

    startup_total = sum(item.amount for item in a.startup_costs)
    loan_amount = a.loan.amount if a.loan else 0
    funding = Funding(
        startup_total=startup_total,
        own_funds=a.own_funds,
        loan_amount=loan_amount,
        gap=max(startup_total - a.own_funds - loan_amount, 0),
        own_share=round(a.own_funds / startup_total, 3) if startup_total else None,
    )
    if funding.gap:
        warnings.append(Notice(code="funding_gap", params={"gap": funding.gap}))

    expected = next(s for s in scenarios if s.name == "expected")
    payback = None
    if startup_total and expected.profit_before_loan > 0:
        payback = round(startup_total / expected.profit_before_loan, 1)

    bad = scenarios[0]
    if loan_payment and bad.profit_before_loan < loan_payment:
        warnings.append(
            Notice(
                code="bad_scenario_cannot_cover_loan",
                params={"profit": bad.profit_before_loan, "payment": loan_payment},
            )
        )

    return ModelResult(
        rules_version=rules.version,
        scenarios=scenarios,
        break_even_customers_per_day=_break_even(a, 0.0, rules),
        break_even_with_loan_customers_per_day=(
            _break_even(a, float(loan_payment), rules) if loan_payment else None
        ),
        funding=funding,
        loan_schedule=schedule,
        payback_months=payback,
        warnings=warnings,
    )
