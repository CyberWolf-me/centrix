"""A person's income is the salary they stated; refunds and their own top-ups are not income."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import create_app
from app.money import ingest
from app.money.calc import spending
from app.money.categories import classify
from app.money.ingest.statement import ParsedRow

# A made-up November: one's own cash put on the card, a friend paying back, a refund, two costs.
ROWS = [
    ParsedRow(date(2026, 11, 2), 1_000_000, "in", "Перевод на карту",
              "Пополнение счёта через cash in банкомат"),
    ParsedRow(date(2026, 11, 3), 200_000, "in", "Anvar T.", "Зачисление перевода"),
    ParsedRow(date(2026, 11, 4), 300_000, "out", "Korzinka", "Xarid"),
    ParsedRow(date(2026, 11, 5), 100_000, "out", "Yandex Go", "Taksi"),
    ParsedRow(date(2026, 11, 6), 50_000, "in", "CITY TAXI OPLATA", "Возврат покупки"),
]  # fmt: skip


def test_a_refund_and_a_top_up_are_not_income():
    sorted_as = [c.category for c in classify(ROWS)]
    assert sorted_as == ["own_transfer", "transfer_in", "groceries", "transport", "refund"]
    assert [c.category for c in classify(ROWS, "business")][4] == "refund"


def test_the_summary_nets_refunds_and_leaves_top_ups_out():
    rows = [
        {"date": r.date, "amount": r.amount, "direction": r.direction, "category": c.category}
        for r, c in zip(ROWS, classify(ROWS), strict=True)
    ]
    (month,) = spending.summary(rows)["months"]
    assert month["income"] == 200_000  # only the friend's transfer
    assert month["outflow"] == 350_000  # 300 000 + 100 000 - 50 000 back


@pytest.fixture
def client():
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


def test_the_month_is_measured_against_the_stated_salary(client):
    made = client.post(
        "/api/workspaces",
        json={"kind": "personal", "language": "en", "profile": {"salary": 6_000_000}},
    )
    wid = made.json()["id"]
    with db.session() as s:
        ingest.store(s, s.get(db.Business, wid), ROWS)

    out = client.get(f"/api/workspaces/{wid}?lang=en").json()
    assert out["summary"]["income_monthly"] == 6_000_000
    assert out["summary"]["income_source"] == "stated"
    assert out["debt"]["income_confirmed"] == 6_000_000
    month = out["month"]
    assert (month["month"], month["day"], month["days"], month["days_left"]) == (
        "2026-11", "2026-11-06", 30, 25,
    )  # fmt: skip
    assert (month["income"], month["spent"], month["left"]) == (6_000_000, 350_000, 5_650_000)
    assert month["per_day"] == 5_650_000 // 25
    assert month["pace"] == 6_000_000 * 6 // 30
    assert [c["category"] for c in month["by_category"]] == ["groceries", "transport"]
    spent_by_day = [d["spent"] for d in month["daily"]]
    assert spent_by_day == [0, 0, 0, 300_000, 100_000, 0]  # the refund on the 6th: never below 0
    assert month["before"] is None  # no October rows to compare with

    # The salary can be changed later; the month follows.
    changed = client.patch(f"/api/workspaces/{wid}/profile", json={"salary": 7_000_000})
    assert changed.json()["profile"]["salary"] == 7_000_000
    month = client.get(f"/api/workspaces/{wid}?lang=en").json()["month"]
    assert (month["income"], month["left"]) == (7_000_000, 6_650_000)


def test_without_a_stated_salary_the_statement_is_the_income(client):
    wid = client.post("/api/workspaces", json={"kind": "personal"}).json()["id"]
    with db.session() as s:
        ingest.store(s, s.get(db.Business, wid), ROWS)
    out = client.get(f"/api/workspaces/{wid}").json()
    assert out["summary"]["income_source"] == "statement"
    assert out["month"]["income_source"] == "statement"
    assert out["month"]["earned"] == 200_000
