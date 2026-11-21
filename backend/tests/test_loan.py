from datetime import date

import pytest

from app.calc.loan import LoanRequest, annuity_payment, build_schedule, loan_options
from app.rules import load_loan_rules


@pytest.mark.parametrize(
    "term, payment, interest",
    [(36, 7_846_571, 82_476_539), (48, 6_520_367, 112_977_621), (60, 5_753_593, 145_215_590)],
)
def test_annuity_200m_at_24_percent(term, payment, interest):
    s = build_schedule(200_000_000, 0.24, term)
    assert s.max_payment == payment
    assert s.total_interest == pytest.approx(interest, abs=term)  # row rounding
    assert s.rows[-1].balance == 0
    assert sum(r.principal for r in s.rows) == pytest.approx(200_000_000, abs=term)
    assert s.total_paid == pytest.approx(200_000_000 + s.total_interest, abs=term)


def test_matches_a_bank_published_example():
    # TBC Bank's page: 10 mln so'm, 3 months, 33% -> 10,554,973 repaid in total.
    s = build_schedule(10_000_000, 0.33, 3)
    assert s.total_paid == pytest.approx(10_554_973, rel=1e-5)


def test_differentiated_schedule():
    s = build_schedule(120_000_000, 0.12, 12, method="differentiated")
    assert [r.principal for r in s.rows] == [10_000_000] * 12
    assert s.rows[0].interest == 1_200_000
    assert s.rows[0].payment == 11_200_000
    assert s.total_interest == 7_800_000
    assert s.max_payment == 11_200_000


def test_grace_period_is_interest_only():
    s = build_schedule(100_000_000, 0.24, 12, grace_months=3)
    assert [r.payment for r in s.rows[:3]] == [2_000_000] * 3
    assert [r.principal for r in s.rows[:3]] == [0, 0, 0]
    assert s.grace_payment == 2_000_000
    assert s.max_payment == round(annuity_payment(100_000_000, 0.24, 9))
    assert s.rows[-1].balance == 0


def test_zero_rate():
    s = build_schedule(12_000_000, 0.0, 12)
    assert s.max_payment == 1_000_000
    assert s.total_interest == 0


def test_effective_rate():
    rate = build_schedule(1_000_000, 0.24, 12).effective_annual_rate
    assert rate == pytest.approx(0.26824, abs=1e-5)


@pytest.mark.parametrize("grace", [-1, 12, 13])
def test_bad_grace_is_rejected(grace):
    with pytest.raises(ValueError):
        build_schedule(1_000_000, 0.2, 12, grace_months=grace)


# ------------------------------------------------------------ eligibility


def request(**overrides) -> LoanRequest:
    base = {
        "amount": 200_000_000,
        "term_months": 36,
        "legal_form": "mchj",
        "business_age_months": 0,
        "collateral_value": 250_000_000,
        "project_cost": 350_000_000,
        "own_funds": 150_000_000,
    }
    return LoanRequest(**(base | overrides))


def by_id(options):
    return {r.product_id: r for r in options.results}


def checks(result):
    return {c.code: c for c in result.checks}


def test_rules_file_is_complete():
    rules = load_loan_rules()
    assert len(rules.products) >= 12
    assert len({p.id for p in rules.products}) == len(rules.products)
    assert all(p.source_url.startswith("http") for p in rules.products)
    assert rules.checked == date(2026, 11, 17)


def test_new_business_fails_products_that_need_a_track_record():
    res = by_id(loan_options(request()))
    assert not res["hamkor_business_development"].eligible
    assert checks(res["hamkor_business_development"])["business_age"].status == "fail"
    assert not res["mkb_imkoniyat"].eligible
    assert res["ipak_yoli_ilk_qadam"].eligible  # start-up product


def test_established_business_with_enough_collateral():
    r = by_id(loan_options(request(business_age_months=12)))["hamkor_business_development"]
    assert r.eligible
    c = checks(r)
    assert c["collateral"].params == {"needed": 250_000_000, "offered": 250_000_000}
    assert c["own_share"].status == "pass"
    assert r.payment_at_rate_max == round(annuity_payment(200_000_000, 0.28, 36))


def test_too_little_collateral_fails():
    r = by_id(loan_options(request(business_age_months=12, collateral_value=100_000_000)))
    assert checks(r["hamkor_business_development"])["collateral"].status == "fail"


def test_unsecured_part_reduces_collateral_and_unknown_is_reported():
    r = by_id(loan_options(request(business_age_months=12)))["mkb_imkoniyat"]
    c = checks(r)["collateral"]
    assert c.status == "unknown"
    assert c.params["typical_needed"] == 125_000_000  # (200 - 100 unsecured) x 1.25
    assert r.eligible


def test_term_by_purpose():
    r = by_id(loan_options(request(business_age_months=12, purpose="working_capital")))
    hamkor = r["hamkor_business_development"]
    assert checks(hamkor)["term_max"].status == "fail"  # 36 months asked, 18 allowed
    assert hamkor.payment_at_rate_max is None


def test_programme_products_need_the_right_audience():
    assert not by_id(loan_options(request()))["brb_yosh_tadbirkor"].eligible
    assert by_id(loan_options(request(audiences=["youth"])))["brb_yosh_tadbirkor"].eligible


def test_legal_form_restriction():
    res = by_id(loan_options(request(amount=100_000_000, term_months=12)))
    assert not res["ipak_yoli_online_yatt"].eligible


def test_eligible_products_come_first():
    flags = [r.eligible for r in loan_options(request(business_age_months=12)).results]
    assert flags == sorted(flags, reverse=True)
    assert loan_options(request()).typical_collateral_needed == 250_000_000


@pytest.mark.parametrize(
    "args",
    [
        (200_000_000, 0.24, 36),
        (200_000_000, 0.24, 36, 6),
        (200_000_000, 0.24, 36, 0, "differentiated"),
        (10_000_000, 0.33, 3),
        (7_777_777, 0.2599, 17, 2),
    ],
)
def test_schedule_adds_up_to_the_som(args):
    s = build_schedule(*args)
    assert all(row.payment == row.interest + row.principal for row in s.rows)
    assert sum(row.principal for row in s.rows) == s.amount
    assert s.rows[-1].balance == 0
    assert s.total_paid == s.amount + s.total_interest
