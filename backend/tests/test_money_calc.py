"""The money calculators against cases worked out by hand (the arithmetic is in the comments)."""

from datetime import date, timedelta

import pytest

from app.calc.loan import annuity_payment
from app.money.calc import (
    cashflow,
    debt,
    deposit,
    health,
    idle,
    recurring,
    score,
    spending,
    tax_business,
    tax_personal,
)
from app.money.rules import UnverifiedFigure, load_deposits, load_merchants


def row(day, amount, direction="out", counterparty="", category="other", **extra):
    return {
        "date": date.fromisoformat(day),
        "amount": amount,
        "direction": direction,
        "counterparty": counterparty,
        "category": category,
        **extra,
    }


# ---------------------------------------------------------------- spending

LEDGER = [
    row("2026-09-01", 300_000, "out", "Korzinka", "groceries"),
    row("2026-09-05", 10_000_000, "in", "Ish joyi MChJ", "salary"),
    row("2026-09-30", 700_000, "out", "Korzinka", "groceries"),
    row("2026-10-05", 10_000_000, "in", "Ish joyi MChJ", "salary"),
    row("2026-10-10", 2_000_000, "out", "Uy egasi", "housing"),
    row("2026-10-31", 1_000_000, "out", "Korzinka", "groceries"),
    row("2026-11-05", 10_000_000, "in", "Ish joyi MChJ", "salary"),
    row("2026-11-12", 500_000, "out", "Korzinka", "groceries"),
]


def test_summary_averages_only_the_full_months():
    s = spending.summary(LEDGER)
    # September and October reach both ends of the month; November stops on the 12th.
    assert [(m["month"], m["full"]) for m in s["months"]] == [
        ("2026-09", True),
        ("2026-10", True),
        ("2026-11", False),
    ]
    assert s["months"][0] == {
        "month": "2026-09", "income": 10_000_000, "outflow": 1_000_000, "full": True,
        "net": 9_000_000,
    }  # fmt: skip
    assert s["income_monthly"] == 10_000_000  # (10 + 10) / 2
    assert s["outflow_monthly"] == 2_000_000  # (1.0 + 3.0) / 2
    assert s["savings_rate"] == 0.8  # (10 - 2) / 10
    groceries = s["by_category"][0]
    assert groceries["category"] == "groceries"
    assert groceries["total"] == 2_500_000  # all three months
    assert groceries["monthly"] == 1_000_000  # (1.0 + 1.0) / 2
    assert groceries["share"] == 0.556  # 2.5 / 4.5
    assert s["top_merchants"][0] == {
        "counterparty": "Korzinka", "total": 2_500_000, "times": 4, "category": "groceries",
    }  # fmt: skip


def test_summary_without_a_full_month_scales_to_thirty_days():
    s = spending.summary([row("2026-11-01", 100_000), row("2026-11-10", 200_000)])
    assert s["full_months"] == 0
    assert s["outflow_monthly"] == 900_000  # 300 000 over 10 days x 30
    assert spending.summary([])["outflow_monthly"] == 0


def test_summary_keeps_the_last_months_only():
    old = [row("2026-05-10", 5_000_000, "out", "Eski")]
    assert len(spending.summary(old + LEDGER, months=3)["months"]) == 3
    assert spending.summary(old + LEDGER, months=3)["top_merchants"][0]["counterparty"] != "Eski"


# ---------------------------------------------------------------- recurring


def monthly(name, amounts, first="2026-09-08", direction="out", category="subscriptions"):
    day = date.fromisoformat(first)
    return [
        row((day + timedelta(days=30 * i)).isoformat(), amount, direction, name, category, id=i)
        for i, amount in enumerate(amounts)
    ]


def test_three_monthly_payments_are_a_series():
    (series,) = recurring.detect(monthly("Spotify", [44_900, 44_900, 44_900]))
    assert series == {
        "key": "out:spotify",
        "counterparty": "Spotify",
        "direction": "out",
        "amount": 44_900,
        "cadence": "monthly",
        "times": 3,
        "last_date": "2026-11-07",
        "next_date": "2026-12-07",
        "kind": "subscription",
        "category": "subscriptions",
        "txn_ids": [0, 1, 2],
    }


def test_amounts_within_ten_percent_still_count():
    assert len(recurring.detect(monthly("Kommunal", [372_000, 389_500, 384_000]))) == 1
    assert recurring.detect(monthly("Kommunal", [300_000, 345_000])) == []  # 15% apart


def test_a_shop_visited_often_is_not_a_series():
    visits = [
        row(f"2026-09-{d:02d}", a, "out", "Korzinka", "groceries")
        for d, a in ((2, 200_000), (9, 310_000), (15, 150_000), (22, 205_000), (28, 90_000))
    ] + [row("2026-10-02", 201_000, "out", "Korzinka", "groceries")]
    # 2 Sep and 2 Oct are 30 days apart with like amounts, but 22 Sep is like them too.
    assert recurring.detect(visits) == []


def test_gaps_outside_25_to_35_days_break_a_series():
    assert (
        recurring.detect([row("2026-09-01", 100, "out", "X"), row("2026-10-20", 100, "out", "X")])
        == []
    )
    assert (
        recurring.detect([row("2026-09-01", 100, "out", "X"), row("2026-09-20", 100, "out", "X")])
        == []
    )
    ok = [row("2026-09-01", 100, "out", "X"), row("2026-09-26", 100, "out", "X")]  # 25 days
    assert len(recurring.detect(ok)) == 1


def test_kinds_follow_the_category_and_direction():
    rows = (
        monthly("Ish joyi MChJ", [9_000_000] * 2, direction="in", category="salary")
        + monthly("Aziz T.", [4_500_000] * 2, direction="in", category="rent_income")
        + monthly("Bank kredit", [1_350_000] * 2, category="loans")
        + monthly("Uzum Nasiya", [620_000] * 2, category="instalments")
        + monthly("Onam", [1_000_000] * 2, category="family")
    )
    kinds = {s["counterparty"]: s["kind"] for s in recurring.detect(rows)}
    assert kinds == {
        "Ish joyi MChJ": "income",
        "Aziz T.": "rent",
        "Bank kredit": "loan",
        "Uzum Nasiya": "instalment",
        "Onam": "transfer",
    }
    assert [s["direction"] for s in recurring.detect(rows)][:2] == ["in", "in"]  # income first


def test_overlaps_finds_the_bundle_and_the_single_service():
    series = recurring.detect(
        monthly("Yandex Plus", [39_000] * 3)
        + monthly("Spotify", [44_900] * 3)
        + monthly("Beeline", [70_000] * 3, category="mobile_internet")
    )
    (music,) = recurring.overlaps(series, load_merchants())
    assert music["covers"] == "music"
    assert [i["counterparty"] for i in music["items"]] == ["Yandex Plus", "Spotify"]
    assert music["keep"] == "out:yandex-plus"  # the bundle covers more
    assert music["monthly_total"] == 83_900
    assert music["could_save"] == 44_900
    assert (
        recurring.overlaps(recurring.detect(monthly("Spotify", [44_900] * 3)), load_merchants())
        == []
    )


# ---------------------------------------------------------------- idle


def test_idle_is_the_lowest_balance_less_the_cushion_rounded_down_to_100_000():
    days = [(date(2026, 11, 1) + timedelta(days=i), 9_000_000) for i in range(20)]
    days[7] = (days[7][0], 6_400_000)
    # 6 400 000 - 2 380 000 x 1.0 = 4 020 000 -> 4 000 000
    assert idle.idle_balance(days, 2_380_000, 1.0) == {
        "min_balance": 6_400_000,
        "min_date": "2026-11-08",
        "days": 20,
        "cushion": 2_380_000,
        "idle": 4_000_000,
    }
    assert idle.idle_balance(days, 2_380_000, 3.0)["idle"] == 0  # cushion 7.14 mln > 6.4 mln
    assert idle.idle_balance([], 1_000_000, 1.0)["idle"] == 0


def test_idle_looks_only_at_the_window():
    days = [(date(2026, 8, 1), 100_000)] + [
        (date(2026, 11, 1) + timedelta(days=i), 5_050_000) for i in range(10)
    ]
    assert idle.idle_balance(days, 0, 1.0, window_days=60)["min_balance"] == 5_050_000
    assert idle.idle_balance(days, 0, 1.0, window_days=60)["idle"] == 5_000_000
    assert idle.idle_balance(days, 0, 1.0, window_days=365)["min_balance"] == 100_000


def test_daily_balances_take_the_lowest_point_and_carry_over_quiet_days():
    rows = [
        row("2026-11-01", 1, balance_after=500),
        row("2026-11-01", 1, balance_after=300),
        row("2026-11-01", 1, "in", balance_after=900),
        row("2026-11-04", 1, balance_after=700),
        row("2026-11-04", 1, "in", "cash", balance_after=None),
    ]
    assert idle.daily_balances(rows) == [
        (date(2026, 11, 1), 300),
        (date(2026, 11, 2), 900),
        (date(2026, 11, 3), 900),
        (date(2026, 11, 4), 700),
    ]


# ---------------------------------------------------------------- deposit


def test_deposit_interest_is_rounded_down():
    # 4 000 000 x 20% / 12 = 66 666.67 -> 66 666 a month; a year without capitalisation: 800 000
    assert deposit.project(4_000_000, 20, 12, capitalised=False) == {
        "monthly_interest": 66_666,
        "total_interest": 800_000,
        "final": 4_800_000,
    }
    assert deposit.project(4_000_000, 20, 6)["total_interest"] == 400_000
    # with capitalisation: 4 000 000 x ((1 + 0.2/12)^12 - 1) = 877 564.4 -> 877 564
    assert deposit.project(4_000_000, 20, 12, capitalised=True)["total_interest"] == 877_564
    assert deposit.project(0, 20, 12)["final"] == 0
    with pytest.raises(ValueError):
        deposit.project(-1, 20, 12)


def test_rank_orders_by_interest_and_leaves_unverified_out():
    offers = [
        {"bank": "A", "name": "term", "rate": 18, "term_months": 13, "min_amount": 100_000,
         "flexible": False, "verified": True},
        {"bank": "B", "name": "any time", "rate": 13, "term_months": None, "flexible": True,
         "verified": True},
        {"bank": "C", "name": "aggregator", "rate": 20, "term_months": 25, "verified": False},
        {"bank": "D", "name": "big", "rate": 25, "min_amount": 50_000_000, "verified": True},
    ]  # fmt: skip
    ranked = deposit.rank(offers, 4_000_000)
    assert [r["bank"] for r in ranked] == ["A", "B"]
    assert ranked[0]["monthly_interest"] == 60_000  # 4 000 000 x 18% / 12
    assert ranked[0]["yearly_interest"] == 720_000
    assert ranked[0]["term_interest"] == 780_000  # 13 months
    assert ranked[1]["term_interest"] is None  # open-ended
    assert [r["bank"] for r in deposit.rank(offers, 4_000_000, need_flexible=True)] == ["B"]
    with_unverified = deposit.rank(offers, 4_000_000, allow_unverified=True)
    assert (with_unverified[0]["bank"], with_unverified[0]["verified"]) == ("C", False)


def test_rank_reads_the_published_products_file():
    flexible = deposit.rank(load_deposits(), 2_100_000, need_flexible=True)
    assert flexible and all(r["flexible"] and r["verified"] for r in flexible)
    assert flexible[0]["monthly_interest"] == int(2_100_000 * flexible[0]["rate"] / 100 / 12)


def test_deposit_guarantee():
    assert deposit.guarantee(150_000_000) == {"covered": True, "limit": 200_000_000}
    assert deposit.guarantee(250_000_000)["covered"] is False
    assert deposit.guarantee(5, limit=4) == {"covered": False, "limit": 4}


# ---------------------------------------------------------------- debt


def test_debt_load_of_the_worked_example():
    load = debt.load(14_500_000, 4_500_000, [620_000, 410_000, 1_350_000])
    assert load["payments"] == 2_380_000
    assert load["dsti_confirmed"] == 0.1641  # 2 380 000 / 14 500 000 = 16.4%
    assert load["dsti_all"] == 0.1253  # 2 380 000 / 19 000 000
    assert load["cap"] == 0.5
    assert load["room_payment_confirmed"] == 4_870_000  # 7 250 000 - 2 380 000
    assert load["room_payment_all"] == 7_120_000  # 9 500 000 - 2 380 000
    assert debt.load(0, 0, 500_000)["dsti_all"] is None
    assert debt.load(1_000_000, 0, 900_000)["room_payment_confirmed"] == 0


def test_max_loan_fits_the_room_and_is_a_round_figure():
    amount = debt.max_loan(4_870_000, 24, 36)
    assert amount == 124_100_000
    assert (
        annuity_payment(amount, 0.24, 36) <= 4_870_000 < annuity_payment(amount + 100_000, 0.24, 36)
    )
    assert debt.max_loan(0, 24, 36) == 0


def test_dti_cap_and_schedule():
    assert debt.dti_cap(14_500_000, confirmed=True) == 116_000_000  # 8 x
    assert debt.dti_cap(14_500_000, confirmed=False) == 72_500_000  # 5 x
    # The bank-published example of app.calc.loan: 10 mln, 3 months, 33% -> 10 554 973 in total.
    assert debt.schedule(10_000_000, 33, 3).total_paid == 10_554_973


# ---------------------------------------------------------------- score and health


def test_score_parts_add_up():
    result = score.estimate(0.1641, 1.0, 3, 0.763, 1.67)
    # 35 (load under 20%) + 30 (all on time) + 7 (3 of 6 months) + 7 (76% confirmed) + 5 (1.67/3)
    assert [f["points"] for f in result["factors"]] == [35, 30, 7, 7, 5]
    assert (result["points"], result["band"]) == (84, "strong")
    weak = score.estimate(0.40, 0.75, 3, 0.5, 1.5)
    assert [f["points"] for f in weak["factors"]] == [12, 22, 7, 5, 5]
    assert (weak["points"], weak["band"]) == (51, "fair")
    assert [f["effect"] for f in weak["factors"]] == ["-", "+", "-", "+", "+"]
    assert score.estimate(0.9, 0.0, 0, 0.0, 0.0)["band"] == "weak"


def test_health_parts_add_up():
    # Every input is half way: 15 + 12 (12.5 down) + 12 (12.5 down) + 5 + 5
    result = health.score(0.10, 1.5, 0.35, 0.06, 0.25)
    assert [(p["key"], p["points"], p["max"]) for p in result["parts"]] == [
        ("savings_rate", 15, 30),
        ("cushion", 12, 25),
        ("debt_load", 12, 25),
        ("subscriptions", 5, 10),
        ("idle", 5, 10),
    ]
    assert result["points"] == 49
    assert health.score(0.5, 12, 0.0, 0.0, 0.0)["points"] == 100
    assert health.score(-0.3, 0, 0.9, 0.5, 1.0)["points"] == 0


# ---------------------------------------------------------------- personal tax


def test_salary_tax_withheld_grosses_up_the_net_pay():
    # gross = 14 500 000 / 0.88 = 16 477 272.7 -> 16 477 273; tax = 1 977 273
    assert tax_personal.salary_tax_withheld(14_500_000) == {
        "net": 14_500_000, "gross": 16_477_273, "tax": 1_977_273, "rate": 12.0,
    }  # fmt: skip
    assert tax_personal.salary_tax_withheld(880_000)["tax"] == 120_000


def test_rent_tax_and_its_dates():
    assert tax_personal.rent(4_500_000)["tax"] == 540_000  # 4 500 000 x 12%
    assert tax_personal.rent(54_000_000, 2026) == {
        "base": 54_000_000, "rate": 12.0, "tax": 6_480_000,
        "declare_by": "2027-04-01", "pay_by": "2027-06-01",
    }  # fmt: skip


def test_tuition_refund_is_capped_by_the_tax_withheld():
    assert tax_personal.tuition_refund(9_800_000, 23_727_276) == 1_176_000  # 12% of 9 800 000
    assert tax_personal.tuition_refund(9_800_000, 1_000_000) == 1_000_000
    assert tax_personal.tuition_refund(9_800_000, 0) == 0


def test_duties_from_a_ledger():
    rows = [
        row("2026-09-05", 14_500_000, "in", "Orient Soft MChJ", "salary", id=1),
        row("2026-09-10", 4_500_000, "in", "Aziz T.", "rent_income", id=2),
        row("2026-10-09", 4_500_000, "in", "Aziz T.", "rent_income", id=3),
        row("2026-09-12", 9_800_000, "out", "TDIU kontrakt to'lovi", "education", id=4),
        row("2026-09-20", 300_000, "out", "Ingliz tili kursi", "education", id=5),
        row("2026-10-01", 6_000_000, "in", "Upwork Global", "other_income", id=6),
    ]
    series = [{"direction": "in", "kind": "rent", "amount": 4_500_000}]
    rent, tuition, abroad = tax_personal.duties(rows, series)
    assert rent["kind"] == "rent_undeclared"
    assert (rent["amount_base"], rent["tax"]) == (9_000_000, 1_080_000)
    assert (rent["due"], rent["pay_by"]) == ("2027-04-01", "2027-06-01")
    assert (rent["monthly_base"], rent["monthly_tax"]) == (4_500_000, 540_000)
    assert rent["txn_ids"] == [2, 3]
    assert tuition["kind"] == "tuition_refund"
    assert tuition["amount_base"] == 9_800_000  # the language course is not a university fee
    assert tuition["tax"] == 1_176_000  # under the 1 977 273 withheld from the one salary
    assert tuition["withheld"] == 1_977_273
    assert (abroad["kind"], abroad["amount_base"], abroad["tax"]) == (
        "foreign_income", 6_000_000, 720_000,
    )  # fmt: skip
    assert tax_personal.duties([]) == []
    assert tax_personal.duties(rows, year=2025) == []


# ---------------------------------------------------------------- business tax


def test_turnover_tax_is_one_percent_but_unconfirmed():
    with pytest.raises(UnverifiedFigure, match="turnover_tax_small"):
        tax_business.turnover(150_000_000, "yatt")
    result = tax_business.turnover(150_000_000, "yatt", allow_unverified=True)
    assert (result["rate"], result["tax"], result["verified"]) == (1.0, 1_500_000, False)
    assert (
        tax_business.turnover(65_491_500, "self_employed", allow_unverified=True)["tax"] == 654_915
    )
    over = tax_business.turnover(1_200_000_000, "yatt", allow_unverified=True)
    assert (over["tax"], over["over_threshold"]) == (None, True)
    company = tax_business.turnover(150_000_000, "llc")  # 4%, from the older rules file
    assert (company["tax"], company["verified"]) == (6_000_000, True)
    with pytest.raises(ValueError):
        tax_business.turnover(1, "cooperative")


def test_social_tax():
    assert tax_business.social("yatt", 440_000, 3) == 1_320_000  # 1 BRV a month
    assert tax_business.social("llc", 440_000, 12) == 0
    with pytest.raises(UnverifiedFigure):
        tax_business.social("self_employed", 440_000, 12)
    assert tax_business.social("self_employed", 440_000, 12, allow_unverified=True) == 440_000
    assert tax_business.social("self_employed", 440_000, 13, allow_unverified=True) == 880_000


def test_compare_regimes_for_a_year():
    with pytest.raises(UnverifiedFigure):
        tax_business.compare(600_000_000, 400_000_000, 2)
    alone, trader, company = tax_business.compare(
        600_000_000, 400_000_000, 2, payroll_year=84_000_000, allow_unverified=True
    )
    assert (alone["regime"], alone["available"], alone["reason"]) == (
        "self_employed", False, "no_staff_allowed",
    )  # fmt: skip
    # sole trader: 1% x 600 mln + 12 x 440 000 for the owner + 2 x 440 000 for the staff
    assert [line["amount"] for line in trader["lines"]] == [6_000_000, 5_280_000, 880_000]
    assert (trader["total"], trader["left"]) == (12_160_000, 187_840_000)
    assert trader["verified"] is False  # the 1% is the unconfirmed figure
    # company: 4% x 600 mln + 12% x 84 mln payroll
    assert [line["amount"] for line in company["lines"]] == [24_000_000, 10_080_000]
    assert company["total"] == 34_080_000
    no_payroll = tax_business.compare(600_000_000, 400_000_000, 2, allow_unverified=True)[2]
    assert (no_payroll["complete"], no_payroll["total"]) == (False, 24_000_000)


def test_report_pack_groups_by_tax_class():
    rows = [
        row("2026-09-03", 2_000_000, "in", "Terminal", "sales", tax_class="business_income"),
        row("2026-10-03", 3_000_000, "in", "Terminal", "sales", tax_class="business_income"),
        row("2026-10-04", 1_200_000, "out", "Un savdo", "supplies", tax_class="business_expense"),
        row("2026-10-05", 500_000, "out", "Bankomat", "cash_out", tax_class="none"),
    ]
    pack = tax_business.report_pack(rows, "2026-10")
    assert pack["period"] == {"from": "2026-10-01", "to": "2026-10-31"}
    assert pack["income"] == [
        {"tax_class": "business_income", "category": "sales", "total": 3_000_000, "count": 1}
    ]
    assert pack["totals"] == {
        "income": 3_000_000, "expense": 1_700_000, "business_income": 3_000_000,
        "business_expense": 1_200_000, "net": 1_300_000,
    }  # fmt: skip
    assert tax_business.report_pack(rows, "2026-Q3")["totals"]["income"] == 2_000_000
    assert tax_business.report_pack(rows, "2026")["totals"]["income"] == 5_000_000
    assert tax_business.report_pack(rows)["period"] == {"from": "2026-09-03", "to": "2026-10-05"}


# ---------------------------------------------------------------- cashflow


def test_forecast_finds_the_day_the_account_runs_short():
    series = [
        {
            "counterparty": "Ijara",
            "direction": "out",
            "amount": 6_000_000,
            "next_date": "2026-12-01",
        },
        {
            "counterparty": "Ish haqi",
            "direction": "out",
            "amount": 2_000_000,
            "next_date": "2026-10-25",
        },
    ]
    owed = [
        {"kind": "receivable", "counterparty": "Kafe", "amount": 3_000_000, "due": "2026-11-11"},
        {"kind": "receivable", "counterparty": "Do'kon", "amount": 1_000_000, "due": "2026-11-22"},
        {"kind": "payable", "counterparty": "Ta'minotchi", "amount": 500_000, "due": "2026-11-23"},
        {"kind": "loan", "counterparty": "Bank", "amount": 9_000_000, "monthly": 900_000,
         "due": None},
    ]  # fmt: skip
    result = cashflow.forecast(
        4_000_000, series, owed, 500_000, 300_000, days=14, start=date(2026, 11, 20)
    )
    by_day = {d["date"]: d for d in result["days"]}
    assert len(result["days"]) == 14
    assert by_day["2026-11-21"]["balance"] == 4_200_000  # + 500 000 - 300 000
    assert by_day["2026-11-22"]["balance"] == 5_400_000  # + 200 000 + 1 000 000 owed to us
    assert by_day["2026-11-23"]["balance"] == 5_100_000  # + 200 000 - 500 000 we owe
    # 25 Nov: the series' next date (25 Oct) is behind us, so it falls on 25 Nov
    assert by_day["2026-11-25"]["balance"] == 3_500_000
    assert by_day["2026-11-25"]["events"][0]["amount"] == -2_000_000
    assert by_day["2026-12-01"]["balance"] == -1_300_000  # 3 500 000 + 6 x 200 000 - 6 000 000
    # The receivable due on 11 Nov is overdue: it is not counted on.
    assert result["gaps"] == [{"date": "2026-12-01", "short_by": 1_300_000, "cause": "Ijara"}]


def test_forecast_without_events_names_daily_spending():
    result = cashflow.forecast(100_000, [], [], 0, 60_000, days=3, start=date(2026, 11, 20))
    assert [d["balance"] for d in result["days"]] == [40_000, -20_000, -80_000]
    assert result["gaps"] == [{"date": "2026-11-22", "short_by": 80_000, "cause": "daily"}]
    assert cashflow.forecast(100_000, [], [], 10, 0, days=3, start=date(2026, 11, 20))["gaps"] == []
