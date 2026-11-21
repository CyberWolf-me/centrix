"""The two sample workspaces end to end: frozen files, their statements, and the whole view."""

import json
from datetime import date

import pytest

from app import db
from app.db import Business, InputSet
from app.money import ingest, personas, view
from app.money.calc import deposit
from app.money.models import BankAccount, BankCancelled, Obligation, Txn
from app.money.rules import load_deposits
from scripts import make_personas

OVERVIEW_KEYS = {
    "profile", "months", "summary", "recurring", "overlaps", "idle", "debt", "score", "health",
    "tax", "obligations", "categories", "as_of",
}  # fmt: skip


@pytest.fixture
def session():
    db.init_engine("sqlite://")
    with db.session() as s:
        yield s


def seeded(session, persona, lang="uz"):
    kind = personas.load(persona)["kind"]
    business = Business(business_type=kind, kind=kind, language=lang)
    session.add(business)
    session.flush()
    personas.seed(session, business, persona)
    return business


# ---------------------------------------------------------------- the frozen files


@pytest.mark.parametrize("persona", personas.PERSONAS)
def test_the_generator_is_deterministic_and_matches_the_frozen_files(persona):
    build = make_personas.BUILDERS[persona]
    first, second = build(), build()
    assert make_personas.json_bytes(first) == make_personas.json_bytes(second)
    assert make_personas.csv_bytes(first) == make_personas.csv_bytes(second)
    assert (personas.FOLDER / f"{persona}.json").read_bytes() == make_personas.json_bytes(first)
    sample = personas.SAMPLES / f"{persona}-statement.csv"
    assert sample.read_bytes() == make_personas.csv_bytes(first)


@pytest.mark.parametrize("persona", personas.PERSONAS)
def test_balances_run_from_the_opening_to_the_closing_balance(persona):
    data = personas.load(persona)
    balance = data["opening_balance"]
    for t in data["transactions"]:
        assert date(2026, 9, 1) <= date.fromisoformat(t["date"]) <= date(2026, 11, 20)
        if t.get("account") == "cash":
            assert t["balance_after"] is None
            continue
        balance += t["amount"] if t["direction"] == "in" else -t["amount"]
        assert t["balance_after"] == balance >= 0
    assert balance == data["closing_balance"]
    assert "category" not in data["transactions"][0]  # sorted by the classifier, not by hand


@pytest.mark.parametrize("persona", personas.PERSONAS)
@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_sample_statements_round_trip_exactly(persona, extension):
    path = personas.SAMPLES / f"{persona}-statement.{extension}"
    parsed = ingest.parse_statement(path.name, path.read_bytes())
    assert parsed == personas.rows(persona, "card")
    assert parsed[-1].balance_after == personas.load(persona)["closing_balance"]


def test_samples_are_listed_for_download():
    listed = personas.samples("en")
    assert [(s["persona"], s["format"]) for s in listed] == [
        ("sardor", "csv"), ("sardor", "xlsx"), ("shirin", "csv"), ("shirin", "xlsx"),
        ("aziza", "csv"), ("aziza", "xlsx"),
    ]  # fmt: skip
    assert listed[0]["filename"] == "sardor-statement.csv"
    assert listed[0]["title"] == "Personal card statement"
    with pytest.raises(KeyError):
        personas.load("nobody")


def test_sardor_follows_the_brief():
    rows = personas.load("sardor")["transactions"]

    def paid(name, direction="out"):
        return [
            (t["date"], t["amount"])
            for t in rows
            if t["counterparty"] == name and t["direction"] == direction
        ]

    assert personas.load("sardor")["opening_balance"] == 9_400_000
    assert paid("Orient Soft MChJ", "in") == [
        ("2026-09-05", 14_500_000), ("2026-10-05", 14_500_000), ("2026-11-05", 14_500_000),
    ]  # fmt: skip
    assert [amount for _, amount in paid("Aziz T.", "in")] == [4_500_000] * 3
    assert paid("TDIU kontrakt to'lovi") == [("2026-09-12", 9_800_000)]
    for name, amount in {
        "Yandex Plus": 39_000, "Netflix": 129_000, "Spotify": 44_900, "iTV": 35_000,
        "Telegram Premium": 49_000, "Uzum Nasiya": 620_000, "Alif Nasiya": 410_000,
        "Kapitalbank kredit": 1_350_000, "Beeline": 70_000, "Uzonline": 149_000,
        "Onam": 1_000_000,
    }.items():  # fmt: skip
        assert [a for _, a in paid(name)] == [amount] * 3, name
    for month in ("2026-09", "2026-10"):
        in_month = [t for t in rows if t["date"].startswith(month)]
        shops = [
            t for t in in_month if t["counterparty"].split()[0] in ("Korzinka", "Makro", "Havas")
        ]
        rides = [t for t in in_month if t["counterparty"] == "Yandex Go"]
        delivery = [t for t in in_month if t["counterparty"] in ("Yandex Eats", "Express24")]
        assert 8 <= len(shops) <= 11
        assert 10 <= len(rides) <= 14
        assert 1_500_000 <= sum(t["amount"] for t in delivery) <= 1_700_000


# ---------------------------------------------------------------- sardor in a workspace


def test_seed_fills_the_workspace(session):
    business = seeded(session, "sardor")
    profile = session.query(InputSet).filter_by(business_id=business.id).one()
    assert (profile.version, profile.data["goal"]) == (
        1, {"kind": "car", "amount": 160_000_000, "months": 18},
    )  # fmt: skip
    assert session.query(Txn).filter_by(business_id=business.id).count() == 161
    assert session.query(Txn).filter_by(needs_review=True).count() == 0
    card = session.query(BankAccount).filter_by(business_id=business.id).one()
    assert (card.kind, card.balance) == ("card", personas.load("sardor")["closing_balance"])
    owed = (
        session.query(Obligation).filter_by(business_id=business.id).order_by(Obligation.id).all()
    )
    assert [(o.kind, o.counterparty, o.monthly, o.months_left) for o in owed] == [
        ("instalment", "Uzum Nasiya", 620_000, 7),
        ("instalment", "Alif Nasiya", 410_000, 4),
        ("loan", "Kapitalbank kredit", 1_350_000, 14),
    ]
    # The same statement uploaded on top of the persona adds nothing.
    path = personas.SAMPLES / "sardor-statement.xlsx"
    again = ingest.store(session, business, ingest.parse_statement(path.name, path.read_bytes()))
    assert (again["added"], again["skipped"]) == (0, 161)


def test_sardor_recurring_series_are_exactly_the_briefed_ones(session):
    out = view.overview(session, seeded(session, "sardor"), "en")
    assert {(s["counterparty"], s["amount"], s["kind"], s["times"]) for s in out["recurring"]} == {
        ("Orient Soft MChJ", 14_500_000, "income", 3),
        ("Aziz T.", 4_500_000, "rent", 3),
        ("Kapitalbank kredit", 1_350_000, "loan", 3),
        ("Onam", 1_000_000, "transfer", 3),
        ("Uzum Nasiya", 620_000, "instalment", 3),
        ("Alif Nasiya", 410_000, "instalment", 3),
        ("Kommunal to'lovlar (Payme)", 384_000, "utility", 3),
        ("Uzonline", 149_000, "utility", 3),
        ("Netflix", 129_000, "subscription", 3),
        ("Beeline", 70_000, "utility", 3),
        ("Telegram Premium", 49_000, "subscription", 3),
        ("Spotify", 44_900, "subscription", 3),
        ("Yandex Plus", 39_000, "subscription", 3),
        ("iTV", 35_000, "subscription", 3),
    }
    salary = out["recurring"][0]
    assert (salary["next_date"], salary["kind_label"], salary["cancelled"]) == (
        "2026-12-05", "Income", False,
    )  # fmt: skip
    music, video = out["overlaps"]
    assert (music["covers"], music["label"]) == ("music", "Music")
    assert {i["counterparty"] for i in music["items"]} == {"Spotify", "Yandex Plus"}
    assert music["could_save"] == 44_900
    assert {i["counterparty"] for i in video["items"]} == {"Yandex Plus", "Netflix", "iTV"}
    assert session.query(Txn).filter_by(recurring_key="out:spotify").count() == 3


def test_sardor_key_figures(session):
    out = view.overview(session, seeded(session, "sardor"), "uz")
    assert OVERVIEW_KEYS <= set(out) and "cashflow" not in out
    assert out["as_of"] == "2026-11-20"  # the last statement date, not the clock
    assert out["profile"]["name"] == "Sardor"

    summary = out["summary"]
    assert [m["month"] for m in out["months"]] == ["2026-09", "2026-10", "2026-11"]
    assert all(m["income"] == 19_000_000 for m in out["months"])
    assert summary["income_monthly"] == 19_000_000  # 14.5 mln salary + 4.5 mln rent
    assert 9_000_000 < out["months"][1]["outflow"] < 11_500_000  # an ordinary month
    assert (
        summary["outflow_monthly"]
        == (out["months"][0]["outflow"] + out["months"][1]["outflow"]) / 2
    )
    assert (summary["needs_review"], summary["sorted_share"]) == (0, 1.0)
    top = summary["by_category"][0]
    assert (top["category"], top["total"], top["name"], top["icon"]) == (
        "education", 9_800_000, "Ta'lim", "graduation-cap",
    )  # fmt: skip

    idle = out["idle"]
    assert idle["min_balance"] == 6_412_300  # the card never went lower in the last 60 days
    assert (idle["min_date"], idle["days"]) == ("2026-10-04", 60)
    # fixed monthly payments: 2 380 000 debts + 1 000 000 support + 603 000 utilities, phone,
    # internet + 296 900 subscriptions
    assert idle["committed_monthly"] == idle["cushion"] == 4_279_900
    assert idle["idle"] == 2_100_000  # floor((6 412 300 - 4 279 900) / 100 000) x 100 000
    assert idle["balance"] == personas.load("sardor")["closing_balance"]

    debt = out["debt"]
    assert (debt["payments"], debt["income_confirmed"], debt["income_other"]) == (
        2_380_000, 14_500_000, 4_500_000,
    )  # fmt: skip
    assert debt["dsti_confirmed"] == 0.1641  # 16.4%
    assert debt["room_payment_confirmed"] == 4_870_000
    assert debt["owed"] == 24_880_000
    assert debt["rule"]["source"].startswith("https://cbu.uz")

    rent, tuition = out["tax"]["findings"]
    assert (rent["kind"], rent["amount_base"], rent["tax"]) == (
        "rent_undeclared",
        13_500_000,
        1_620_000,
    )
    assert (rent["monthly_tax"], rent["due"], rent["pay_by"]) == (
        540_000,
        "2027-04-01",
        "2027-06-01",
    )
    assert (tuition["kind"], tuition["amount_base"], tuition["tax"]) == (
        "tuition_refund", 9_800_000, 1_176_000,
    )  # fmt: skip
    assert tuition["rule"]["verified"] is True and tuition["title"]
    assert out["tax"]["salary_withheld"]["tax"] == 3 * 1_977_273

    assert (out["score"]["points"], out["score"]["band"]) == (84, "strong")
    assert "byuro" in out["score"]["note"]  # our estimate, never the bureau's score
    assert out["health"]["points"] == sum(p["points"] for p in out["health"]["parts"]) == 80
    assert all(p["label"] for p in out["health"]["parts"])

    assert len(out["categories"]) == 24 and out["categories"][0] == {
        "id": "salary", "name": "Ish haqi", "icon": "banknote",
    }  # fmt: skip
    json.dumps(out)  # the whole view is plain data

    # The idle money in the best published deposit that can be left at any time.
    best = deposit.rank(load_deposits(), idle["idle"], need_flexible=True)[0]
    assert best["monthly_interest"] == int(idle["idle"] * best["rate"] / 1200)


def test_what_the_practice_bank_does_shows_in_the_view(session):
    business = seeded(session, "sardor")
    card = session.query(BankAccount).filter_by(business_id=business.id).one()
    card.balance -= 2_000_000  # moved to a deposit
    session.add(
        Txn(business_id=business.id, date=date(2027, 1, 15), amount=2_000_000, direction="out",
            counterparty="Omonat", source="bank", tax_class="transfer", balance_after=card.balance)
    )  # fmt: skip
    session.add(BankCancelled(business_id=business.id, recurring_key="out:spotify", amount=44_900))
    session.commit()
    out = view.overview(session, business, "ru")
    assert out["as_of"] == "2026-11-20"  # the bank's own lines do not move "today"
    assert out["idle"]["idle"] == 100_000  # 2.1 mln less the 2 mln already put aside
    assert out["summary"]["income_monthly"] == 19_000_000
    spotify = next(s for s in out["recurring"] if s["key"] == "out:spotify")
    assert spotify["cancelled"] is True
    assert [g["covers"] for g in out["overlaps"]] == ["video"]  # music is no longer doubled


def test_transactions_list(session):
    business = seeded(session, "sardor")
    page = view.transactions(session, business.id, 5, 0, None, None)
    assert (page["total"], len(page["items"])) == (161, 5)
    assert page["items"][0]["date"] == "2026-11-20"  # newest first
    subscriptions = view.transactions(session, business.id, 50, 0, "subscriptions", None)
    assert subscriptions["total"] == 15
    found = view.transactions(session, business.id, 50, 0, None, "NETFLIX")
    assert (found["total"], found["items"][0]["category"]) == (3, "subscriptions")
    assert (
        view.transactions(session, business.id, 50, 160, None, None)["items"][0]["date"]
        == "2026-09-01"
    )


# ---------------------------------------------------------------- shirin


def test_shirin_overview(session):
    business = seeded(session, "shirin", "ru")
    out = view.overview(session, business, "ru")
    assert OVERVIEW_KEYS | {"cashflow"} <= set(out)
    assert out["as_of"] == "2026-11-20"
    assert len(out["categories"]) == 31
    assert out["summary"]["needs_review"] == 0

    assert {(s["counterparty"], s["amount"], s["times"]) for s in out["recurring"]} >= {
        ("Chilonzor Savdo Majmuasi MChJ", 6_000_000, 3),
        ("Dilnoza Yusupova", 3_500_000, 2),
        ("Malika Rahimova", 3_500_000, 2),
    }
    assert len(out["recurring"]) == 5  # and the two utility bills; no supplier, no daily sales

    (owed,) = out["obligations"]
    assert (owed["kind"], owed["counterparty"], owed["amount"], owed["overdue_days"]) == (
        "receivable", "Bon! kafe", 3_200_000, 9,
    )  # fmt: skip

    tax = out["tax"]
    receipts = sum(
        t.amount for t in session.query(Txn).filter_by(business_id=business.id, direction="in")
    )
    assert (tax["regime"], tax["regime_label"]) == ("yatt", "Индивидуальный предприниматель")
    assert tax["turnover"]["base"] == receipts  # card receipts and the cash sales told by voice
    assert tax["turnover"]["tax"] == round(receipts / 100)  # 1%
    assert tax["turnover"]["verified"] is False  # shown with a "check" label
    assert tax["turnover"]["rule"]["source"].startswith("https://")
    assert tax["social_monthly"]["amount"] == 440_000
    assert [r["regime"] for r in tax["compare"]["rows"]] == ["self_employed", "yatt", "llc"]

    flow = out["cashflow"]
    assert len(flow["days"]) == 30 and flow["days"][0]["date"] == "2026-11-21"
    assert flow["start_balance"] == personas.load("shirin")["closing_balance"]
    wages = next(d for d in flow["days"] if d["date"] == "2026-11-25")
    assert sorted(e["amount"] for e in wages["events"]) == [-3_500_000, -3_500_000]
    # The rent on 1 December does not fit; the overdue 3.2 mln is not counted on.
    assert flow["gaps"][0]["date"] == "2026-12-01"
    assert flow["gaps"][0]["cause"] == "Chilonzor Savdo Majmuasi MChJ"
    assert flow["gaps"][0]["short_by"] > 0
    json.dumps(out)


def test_cash_sales_are_kept_apart_from_the_card(session):
    business = seeded(session, "shirin")
    cash = session.query(Txn).filter_by(business_id=business.id, account="cash").all()
    assert cash and all(
        (t.source, t.category, t.balance_after) == ("voice", "sales", None) for t in cash
    )
    card = session.query(BankAccount).filter_by(business_id=business.id).one()
    assert card.balance == personas.load("shirin")["closing_balance"]


def test_an_empty_workspace_still_has_every_key(session):
    for kind in ("personal", "business"):
        business = Business(business_type=kind, kind=kind, language="en")
        session.add(business)
        session.flush()
        out = view.overview(session, business, "en")
        assert OVERVIEW_KEYS <= set(out)
        assert (out["as_of"], out["recurring"], out["idle"]["idle"]) == (None, [], 0)
        assert ("cashflow" in out) == (kind == "business")
