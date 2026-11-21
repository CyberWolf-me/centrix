"""Tax comparison for a small business: what each regime costs per year.

Pure functions over the rules in rules/tax.yaml. No AI, no I/O.
All money is whole so'm per year.
"""

from __future__ import annotations

from datetime import date
from math import ceil
from typing import Literal

from pydantic import BaseModel, Field

from app.rules import TaxRules, load_tax_rules

LegalForm = Literal["mchj", "yatt"]
Activity = Literal["catering", "trade", "services", "other"]
RegimeCode = Literal["turnover_tax", "simplified_vat", "general"]


class TaxInput(BaseModel):
    legal_form: LegalForm
    activity: Activity
    on_date: date
    # Money the business takes in over a year. Under VAT regimes it is treated as
    # VAT-inclusive, because consumer prices are fixed.
    annual_sales: int = Field(ge=0)
    annual_payroll: int = Field(0, ge=0)
    employees: int = Field(0, ge=0)
    # Part of the payroll paid to staff aged 30 or under who earn at least
    # 2.5 x the minimum wage, in the sectors where the 1% social tax applies.
    young_worker_payroll: int = Field(0, ge=0)
    # Goods and ingredients bought in a year, as paid (VAT-inclusive where charged).
    annual_purchases: int = Field(0, ge=0)
    purchases_share_from_vat_payers: float = Field(0.0, ge=0, le=1)
    # Rent, utilities and other running costs per year; assumed to carry no input VAT.
    annual_other_costs: int = Field(0, ge=0)


class TaxLine(BaseModel):
    code: str
    amount: int


class Notice(BaseModel):
    """A machine-readable remark; the interface turns the code into a sentence."""

    code: str
    params: dict[str, int | float | str] = {}


class RegimeResult(BaseModel):
    regime: RegimeCode
    available: bool
    unavailable_reasons: list[Notice] = []
    lines: list[TaxLine]
    total: int
    notes: list[Notice] = []


class TaxComparison(BaseModel):
    rules_version: str
    bhm: int
    turnover_ceiling_reading_a: int
    turnover_ceiling_reading_b: int
    regimes: list[RegimeResult]
    cheapest: RegimeCode | None
    warnings: list[Notice]
    # Income tax withheld from wages: paid out of the employees' pay, not an extra cost.
    pit_withheld_from_wages: int

    def regime(self, code: RegimeCode) -> RegimeResult:
        return next(r for r in self.regimes if r.regime == code)


def turnover_ceiling_reading_a(rules: TaxRules, on_date: date) -> int:
    """Ceiling under Decree UP-100: a multiple of BHM, from its start date."""
    a = rules.turnover_tax.ceiling_reading_a
    if on_date >= a.valid_from:
        return a.bhm_multiple * rules.bhm_on(on_date)
    return rules.turnover_tax.ceiling_reading_b.amount


def _social_tax_lines(inp: TaxInput, rules: TaxRules) -> list[TaxLine]:
    st = rules.social_tax
    if inp.legal_form == "yatt":
        bhm = rules.bhm_on(inp.on_date)
        return [
            TaxLine(
                code="social_tax_own", amount=round(12 * st.sole_trader_own_bhm_per_month * bhm)
            ),
            TaxLine(
                code="social_tax_employees",
                amount=round(inp.employees * st.sole_trader_employee_bhm_per_year * bhm),
            ),
        ]
    young = min(inp.young_worker_payroll, inp.annual_payroll)
    if inp.on_date >= st.young_worker_until:
        young = 0
    amount = (inp.annual_payroll - young) * st.employer_rate + young * st.young_worker_rate
    return [TaxLine(code="social_tax_payroll", amount=round(amount))]


def _total(lines: list[TaxLine]) -> int:
    return sum(line.amount for line in lines)


def _turnover_tax(inp: TaxInput, rules: TaxRules, ceiling_a: int) -> RegimeResult:
    tt = rules.turnover_tax
    rate = tt.rate_sole_trader if inp.legal_form == "yatt" else tt.rate_company
    lines = [TaxLine(code="turnover_tax", amount=round(inp.annual_sales * rate))]
    lines += _social_tax_lines(inp, rules)
    reasons = []
    if inp.annual_sales > ceiling_a:
        reasons.append(Notice(code="above_turnover_ceiling", params={"ceiling": ceiling_a}))
    notes = [Notice(code="turnover_rate", params={"rate": rate})]
    if inp.activity == "trade" and inp.legal_form == "mchj":
        notes.append(Notice(code="retail_location_rates_not_modelled"))
    return RegimeResult(
        regime="turnover_tax",
        available=not reasons,
        unavailable_reasons=reasons,
        lines=lines,
        total=_total(lines),
        notes=notes,
    )


def _simplified_vat(inp: TaxInput, rules: TaxRules) -> RegimeResult:
    sv = rules.simplified_vat
    # Prices already include the tax, so the tax is 6/106 of what customers pay.
    tax = inp.annual_sales * sv.rate / (1 + sv.rate)
    lines = [TaxLine(code="simplified_vat", amount=round(tax))]
    lines += _social_tax_lines(inp, rules)
    reasons = []
    if inp.activity not in sv.activities:
        reasons.append(Notice(code="activity_not_eligible", params={"activity": inp.activity}))
    if not (sv.valid_from <= inp.on_date < sv.valid_to):
        reasons.append(
            Notice(
                code="regime_not_in_force",
                params={"from": sv.valid_from.isoformat(), "to": sv.valid_to.isoformat()},
            )
        )
    return RegimeResult(
        regime="simplified_vat",
        available=not reasons,
        unavailable_reasons=reasons,
        lines=lines,
        total=_total(lines),
        notes=[Notice(code="no_input_vat_credit"), Notice(code="no_profit_tax")],
    )


def _general(inp: TaxInput, rules: TaxRules) -> RegimeResult:
    vat = rules.vat
    vat_share = vat.rate / (1 + vat.rate)  # VAT inside a VAT-inclusive amount
    output_vat = inp.annual_sales * vat_share
    input_vat = inp.annual_purchases * inp.purchases_share_from_vat_payers * vat_share
    vat_payable = max(output_vat - input_vat, 0.0)

    notes = []
    refund = 0.0
    if inp.activity == "catering" and inp.on_date >= vat.catering_refund_from:
        refund = vat_payable * vat.catering_refund_share
        notes.append(Notice(code="catering_vat_refund", params={"amount": round(refund)}))
    net_vat = vat_payable - refund

    social_lines = _social_tax_lines(inp, rules)
    costs = (
        inp.annual_purchases
        - input_vat
        + inp.annual_payroll
        + _total(social_lines)
        + inp.annual_other_costs
    )
    profit = inp.annual_sales - output_vat - costs
    profit_tax = max(profit, 0.0) * rules.profit_tax.rate
    if inp.legal_form == "yatt":
        notes.append(Notice(code="sole_trader_general_regime_simplified"))

    lines = [
        TaxLine(code="vat", amount=round(net_vat)),
        TaxLine(code="profit_tax", amount=round(profit_tax)),
        *social_lines,
    ]
    return RegimeResult(
        regime="general", available=True, lines=lines, total=_total(lines), notes=notes
    )


def compare_regimes(inp: TaxInput, rules: TaxRules | None = None) -> TaxComparison:
    """Yearly tax under every regime, the cheapest one available, and warnings."""
    rules = rules or load_tax_rules()
    ceiling_a = turnover_ceiling_reading_a(rules, inp.on_date)
    ceiling_b = rules.turnover_tax.ceiling_reading_b.amount

    regimes = [
        _turnover_tax(inp, rules, ceiling_a),
        _simplified_vat(inp, rules),
        _general(inp, rules),
    ]
    available = [r for r in regimes if r.available]
    cheapest = min(available, key=lambda r: r.total).regime if available else None

    warnings: list[Notice] = []
    near = rules.turnover_tax.near_ceiling_share
    if ceiling_a * near <= inp.annual_sales <= ceiling_a:
        warnings.append(
            Notice(
                code="near_turnover_ceiling",
                params={"ceiling": ceiling_a, "share": round(inp.annual_sales / ceiling_a, 3)},
            )
        )
    if ceiling_b < inp.annual_sales <= ceiling_a and ceiling_a != ceiling_b:
        # The Tax Code text still names the lower ceiling. At an even pace of sales,
        # this is the day of the year on which the lower ceiling is reached.
        day = ceil(ceiling_b / inp.annual_sales * 365)
        warnings.append(
            Notice(
                code="turnover_ceiling_readings_differ",
                params={"ceiling_b": ceiling_b, "ceiling_a": ceiling_a, "day_of_year": day},
            )
        )
    if inp.legal_form == "yatt" and inp.employees > rules.sole_trader.max_employees:
        warnings.append(
            Notice(
                code="sole_trader_too_many_employees",
                params={"max": rules.sole_trader.max_employees, "employees": inp.employees},
            )
        )

    return TaxComparison(
        rules_version=rules.version,
        bhm=rules.bhm_on(inp.on_date),
        turnover_ceiling_reading_a=ceiling_a,
        turnover_ceiling_reading_b=ceiling_b,
        regimes=regimes,
        cheapest=cheapest,
        warnings=warnings,
        pit_withheld_from_wages=round(inp.annual_payroll * rules.pit.rate),
    )
