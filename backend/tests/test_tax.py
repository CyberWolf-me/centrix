"""Tax engine against the worked example in the research notes (cafe, 1.296 bn so'm)."""

from datetime import date

import pytest

from app.calc.tax import TaxInput, compare_regimes, turnover_ceiling_reading_a
from app.rules import load_tax_rules

TODAY = date(2026, 11, 17)


def cafe(**overrides) -> TaxInput:
    base = {
        "legal_form": "mchj",
        "activity": "catering",
        "on_date": TODAY,
        "annual_sales": 1_296_000_000,
        "annual_payroll": 216_000_000,
        "employees": 4,
        "annual_purchases": 453_600_000,
        "purchases_share_from_vat_payers": 0.5,
        "annual_other_costs": 180_000_000,
    }
    return TaxInput(**(base | overrides))


def amounts(result) -> dict[str, int]:
    return {line.code: line.amount for line in result.lines}


def test_company_turnover_tax():
    r = compare_regimes(cafe()).regime("turnover_tax")
    assert r.available
    assert amounts(r) == {"turnover_tax": 51_840_000, "social_tax_payroll": 25_920_000}
    assert r.total == 77_760_000


def test_company_simplified_vat():
    r = compare_regimes(cafe()).regime("simplified_vat")
    assert r.available
    assert amounts(r)["simplified_vat"] == 73_358_491
    assert r.total == 99_278_491


def test_company_general_regime_with_catering_refund():
    r = compare_regimes(cafe()).regime("general")
    assert amounts(r)["vat"] == 68_734_286
    assert amounts(r)["profit_tax"] == 45_888_429
    assert r.total == pytest.approx(140_542_714, abs=1)


def test_general_regime_without_refund_outside_catering():
    r = compare_regimes(cafe(activity="services")).regime("general")
    assert amounts(r)["vat"] == 114_557_143
    assert r.total == pytest.approx(186_365_571, abs=1)


def test_cheapest_is_turnover_tax():
    assert compare_regimes(cafe()).cheapest == "turnover_tax"


def test_young_worker_relief():
    r = compare_regimes(cafe(young_worker_payroll=216_000_000)).regime("turnover_tax")
    assert amounts(r)["social_tax_payroll"] == 2_160_000
    assert r.total == 54_000_000


def test_sole_trader_one_percent():
    c = compare_regimes(cafe(legal_form="yatt"))
    r = c.regime("turnover_tax")
    assert amounts(r) == {
        "turnover_tax": 12_960_000,
        "social_tax_own": 5_280_000,
        "social_tax_employees": 1_760_000,
    }
    assert r.total == 20_000_000
    assert c.cheapest == "turnover_tax"
    assert c.pit_withheld_from_wages == 25_920_000


def test_ceiling_follows_bhm_and_decree_date():
    rules = load_tax_rules()
    assert turnover_ceiling_reading_a(rules, date(2026, 5, 31)) == 1_000_000_000
    assert turnover_ceiling_reading_a(rules, date(2026, 8, 31)) == 4_944_000_000
    assert turnover_ceiling_reading_a(rules, TODAY) == 5_280_000_000


def test_warning_when_the_two_readings_of_the_ceiling_differ():
    c = compare_regimes(cafe())
    w = {n.code: n.params for n in c.warnings}
    assert w["turnover_ceiling_readings_differ"]["day_of_year"] == 282  # about 9 October
    assert "near_turnover_ceiling" not in w


def test_no_warning_below_one_billion():
    c = compare_regimes(cafe(annual_sales=900_000_000))
    assert not c.warnings


def test_near_ceiling_warning():
    c = compare_regimes(cafe(annual_sales=4_500_000_000))
    assert "near_turnover_ceiling" in {n.code for n in c.warnings}


def test_above_ceiling_turnover_tax_unavailable():
    c = compare_regimes(cafe(annual_sales=6_000_000_000))
    r = c.regime("turnover_tax")
    assert not r.available
    assert r.unavailable_reasons[0].code == "above_turnover_ceiling"
    assert c.cheapest in ("simplified_vat", "general")


def test_simplified_vat_only_for_listed_activities_and_dates():
    assert not compare_regimes(cafe(activity="other")).regime("simplified_vat").available
    assert not compare_regimes(cafe(on_date=date(2026, 5, 1))).regime("simplified_vat").available


def test_sole_trader_employee_limit_warning():
    c = compare_regimes(cafe(legal_form="yatt", employees=6))
    assert "sole_trader_too_many_employees" in {n.code for n in c.warnings}


def test_loss_gives_no_profit_tax():
    r = compare_regimes(cafe(annual_sales=300_000_000, annual_purchases=105_000_000)).regime(
        "general"
    )
    assert amounts(r)["profit_tax"] == 0
