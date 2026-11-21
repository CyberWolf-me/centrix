"""Financial model against the worked example."""

from datetime import date

from app.calc.model import Assumptions, build_model
from app.rules import load_benchmarks


def dilnoza(**overrides) -> Assumptions:
    base = {
        "legal_form": "mchj",
        "activity": "catering",
        "on_date": date(2026, 11, 17),
        "tax_regime": "turnover_tax",
        "avg_check": 45_000,
        "customers_per_day": {"bad": 45, "expected": 80, "good": 110},
        "cogs_share": 0.35,
        "monthly_payroll": 18_000_000,
        "employees": 4,
        "monthly_rent": 10_000_000,
        "monthly_other_costs": 5_000_000,
        "startup_costs": [{"item": "Everything", "amount": 350_000_000}],
        "own_funds": 150_000_000,
        "loan": {"amount": 200_000_000, "annual_rate": 0.24, "term_months": 36},
    }
    return Assumptions(**(base | overrides))


def test_three_scenarios():
    m = build_model(dilnoza())
    bad, expected, good = (m.scenario(n) for n in ("bad", "expected", "good"))

    assert expected.sales == 108_000_000
    assert expected.taxes == 6_480_000  # 4.32 mln turnover tax + 2.16 mln social tax
    assert expected.profit_before_loan == 30_720_000
    assert expected.loan_payment == 7_846_571
    assert expected.profit_after_loan == 22_873_429
    assert expected.payment_cover == 3.92

    assert bad.sales == 60_750_000
    assert bad.profit_before_loan == 1_897_500
    assert bad.profit_after_loan == -5_949_071
    assert bad.payment_cover == 0.24

    assert good.profit_before_loan == 55_425_000
    assert good.payment_cover == 7.06


def test_break_even():
    m = build_model(dilnoza())
    assert m.break_even_customers_per_day == 42.7
    assert m.break_even_with_loan_customers_per_day == 52.2


def test_funding_payback_and_warning():
    m = build_model(dilnoza())
    assert m.funding.gap == 0
    assert m.funding.own_share == 0.429
    assert m.payback_months == 11.4
    assert "bad_scenario_cannot_cover_loan" in {w.code for w in m.warnings}
    assert m.loan_schedule.total_interest > 82_000_000


def test_funding_gap_is_reported():
    m = build_model(dilnoza(own_funds=100_000_000))
    assert m.funding.gap == 50_000_000
    assert "funding_gap" in {w.code for w in m.warnings}


def test_auto_picks_the_cheapest_regime():
    m = build_model(dilnoza(tax_regime="auto"))
    assert {s.tax_regime for s in m.scenarios} == {"turnover_tax"}


def test_sole_trader_pays_less_tax():
    company = build_model(dilnoza()).scenario("expected")
    trader = build_model(dilnoza(legal_form="yatt")).scenario("expected")
    assert trader.annual_taxes == 20_000_000
    assert trader.profit_before_loan > company.profit_before_loan


def test_without_a_loan():
    m = build_model(dilnoza(loan=None))
    assert m.loan_schedule is None
    assert m.break_even_with_loan_customers_per_day is None
    assert m.scenario("expected").payment_cover is None


def test_falls_back_when_chosen_regime_is_not_allowed():
    m = build_model(dilnoza(customers_per_day={"bad": 45, "expected": 80, "good": 400}))
    assert m.scenario("good").tax_regime != "turnover_tax"  # above the ceiling
    assert "chosen_regime_unavailable" in {w.code for w in m.warnings}


def test_benchmarks_cover_twelve_business_types():
    b = load_benchmarks()
    assert len(b.types) == 12
    for t in b.types.values():
        assert t.customers_per_day[0] <= t.customers_per_day[1] <= t.customers_per_day[2]
        assert 0 < t.gross_margin < 1
        assert {"uz", "ru", "en"} <= set(t.names)
