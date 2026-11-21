"""What it takes to start against the owner's money, and the banks for the missing part.

An owner with 150 mln and no loan for a 275 mln café is told: 125 mln is missing, these banks
lend it. Profit stays without a loan. The worked example (own 150 + loan 200) is unchanged.
"""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_api import DILNOZA

from app import db
from app.agent import scripted
from app.main import create_app
from app.plan.checker import check_text
from app.plan.i18n import tr
from app.plan.skeleton import build_sections
from app.rules import load_benchmarks
from app.services import businesses, instant, plans
from app.services.businesses import BusinessCreate, deep_merge
from app.services.instant import Inputs, compute_results, default_inputs

ON = date(2026, 11, 18)
MLN = 1_000_000
SAMPLE_RESULTS = Path(__file__).parent / "fixtures" / "sample_cafe_results.json"


def results_for(own: int, loan: int = 0, startup: int | None = None, overrides=None) -> dict:
    """compute_results for a café, as create_business would build its inputs."""
    payload = BusinessCreate(
        business_type="cafe",
        own_funds=own,
        loan_amount=loan,
        overrides=overrides or {},
    )
    if startup is not None:
        payload.overrides = deep_merge(
            payload.overrides,
            {"assumptions": {"startup_costs": [{"item": "startup_total", "amount": startup}]}},
        )
    defaults = default_inputs(
        "cafe",
        legal_form=payload.legal_form,
        own_funds=payload.own_funds,
        loan_amount=payload.loan_amount,
        collateral_value=payload.collateral_value,
        on_date=ON,
    )
    inputs = Inputs.model_validate(deep_merge(defaults.model_dump(mode="json"), payload.overrides))
    return compute_results(inputs, "cafe")


def expected(results: dict) -> dict:
    return next(s for s in results["model"]["scenarios"] if s["name"] == "expected")


# ---------------------------------------------------------------- the calculations


def test_own_money_short_of_the_start_lists_banks_for_the_gap():
    r = results_for(150 * MLN, startup=275 * MLN)
    assert r["model"]["funding"]["gap"] == 125 * MLN
    assert r["needed"] == {
        "startup_total": 275 * MLN,
        "own_funds": 150 * MLN,
        "loan_amount": 0,
        "gap": 125 * MLN,
        "enough": False,
        "annual_rate": load_benchmarks().defaults.loan_rate,
        "term_months": load_benchmarks().defaults.loan_term_months,
    }
    loans = r["loans"]
    assert loans["for_gap"] is True and loans["gap"] == 125 * MLN
    eligible = [p for p in loans["results"] if p["eligible"]]
    assert eligible, "some bank lends 125 mln for a new café"
    # The banks were checked for the missing amount, with the owner's share in the project.
    amount = next(c for c in eligible[0]["checks"] if c["code"] == "amount_max")
    assert amount["params"]["asked"] == 125 * MLN
    # No loan was taken: no schedule, no payment, the same profit as without a gap.
    assert r["model"]["loan_schedule"] is None
    assert expected(r)["loan_payment"] == 0
    covered = results_for(300 * MLN, startup=275 * MLN)
    assert expected(r) == expected(covered)
    assert expected(r)["profit_after_loan"] == expected(r)["profit_before_loan"]


def test_enough_own_money_needs_no_loan():
    r = results_for(300 * MLN, startup=275 * MLN)
    assert r["needed"]["enough"] is True
    assert r["needed"]["gap"] == 0
    assert r["loans"] is None


def test_nothing_said_starts_from_the_typical_cost():
    cost = load_benchmarks().types["cafe"].startup_cost
    midpoint = (cost.low + cost.high) // 2
    r = results_for(0, 0)
    assert r["needed"]["startup_total"] == midpoint == 275 * MLN
    assert r["needed"]["gap"] == midpoint
    assert r["needed"]["enough"] is False
    assert r["loans"]["for_gap"] is True and r["loans"]["gap"] == midpoint
    assert any(p["eligible"] for p in r["loans"]["results"])


def test_a_loan_keeps_its_own_bank_matching():
    """With a loan the banks are matched to the loan, as before, even if a gap remains."""
    r = results_for(100 * MLN, loan=100 * MLN, startup=275 * MLN)
    assert r["model"]["funding"]["gap"] == 75 * MLN
    assert "for_gap" not in r["loans"]
    assert r["model"]["loan_schedule"]["amount"] == 100 * MLN


def test_the_worked_example_is_unchanged():
    """The sample café (own 150 + loan 200, no start-up cost) gives exactly what it gave
    before this change; its recorded runs replay against these figures."""
    before = json.loads(SAMPLE_RESULTS.read_text(encoding="utf-8"))
    # SAMPLE_DRAFT: legal form, collateral and overrides, and no start-up cost.
    sample = BusinessCreate(**{k: v for k, v in DILNOZA.items() if k != "description"})
    defaults = default_inputs(
        "cafe",
        legal_form=sample.legal_form,
        own_funds=sample.own_funds,
        loan_amount=sample.loan_amount,
        collateral_value=sample.collateral_value,
        on_date=ON,
    )
    inputs = Inputs.model_validate(deep_merge(defaults.model_dump(mode="json"), sample.overrides))
    now = compute_results(inputs, "cafe")
    assert {k: now[k] for k in before} == before
    assert set(now) - set(before) == {"needed"}
    assert now["needed"]["startup_total"] == 350 * MLN
    assert now["needed"]["gap"] == 0 and now["needed"]["enough"] is False
    # The key figures, written out.
    assert now["model"]["funding"]["startup_total"] == 350 * MLN
    assert expected(now)["loan_payment"] == 7_846_571
    assert "for_gap" not in now["loans"]


# ---------------------------------------------------------------- through the API


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: ON)
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


def create_gap_cafe(client, language="uz") -> dict:
    payload = {
        "business_type": "cafe",
        "language": language,
        "own_funds": 150 * MLN,
        "loan_amount": 0,
        "overrides": {
            "assumptions": {"startup_costs": [{"item": "startup_total", "amount": 275 * MLN}]}
        },
    }
    response = client.post("/api/businesses", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_the_start_up_cost_flows_from_the_draft_and_survives_edits(client):
    view = create_gap_cafe(client)
    business_id = view["business"]["id"]
    assert view["inputs"]["assumptions"]["startup_costs"] == [
        {"item": "startup_total", "amount": 275 * MLN}
    ]
    assert view["results"]["needed"]["gap"] == 125 * MLN
    assert view["results"]["loans"]["for_gap"] is True

    # A change elsewhere keeps the start-up cost and the gap.
    view = client.patch(
        f"/api/businesses/{business_id}/inputs", json={"assumptions": {"employees": 5}}
    ).json()
    assert view["results"]["needed"]["gap"] == 125 * MLN

    # "Add this loan to my plan": the gap becomes the loan, matched and scheduled as usual.
    needed = view["results"]["needed"]
    loan = {
        "amount": needed["gap"],
        "annual_rate": needed["annual_rate"],
        "term_months": needed["term_months"],
    }
    view = client.patch(
        f"/api/businesses/{business_id}/inputs", json={"assumptions": {"loan": loan}}
    ).json()
    assert view["results"]["model"]["funding"]["gap"] == 0
    assert view["results"]["model"]["loan_schedule"]["amount"] == 125 * MLN
    assert "for_gap" not in view["results"]["loans"]
    assert expected(view["results"])["loan_payment"] > 0

    # And removing it brings the banks for the gap back.
    view = client.patch(
        f"/api/businesses/{business_id}/inputs", json={"assumptions": {"loan": None}}
    ).json()
    assert view["results"]["loans"]["for_gap"] is True


@pytest.mark.parametrize("lang", ["uz", "ru", "en"])
def test_the_plan_shows_the_gap_and_the_banks_for_it(client, lang):
    business_id = create_gap_cafe(client, lang)["business"]["id"]
    with db.session() as session:
        business = session.get(db.Business, business_id)
        view = businesses.view(session, business)
        allowed = plans.allowed_for(session, business, lang)
        texts = scripted.section_texts(view, lang)
    sections = {s["id"]: s for s in build_sections(view, lang)}

    startup = sections["startup"]["blocks"]
    rows = [row for b in startup if b["type"] == "table" for row in b["rows"]]
    assert any(row[0] == tr(lang, "startup.gap") for row in rows)
    titles = [b["title"] for b in startup if b["type"] == "table"]
    banks_table = next(b for b in startup if b["type"] == "table" and b["title"] == titles[-1])
    assert titles[-1].startswith(tr(lang, "startup.gap_banks", gap="")[:10])
    eligible = [p for p in view["results"]["loans"]["results"] if p["eligible"]]
    assert [row[0] for row in banks_table["rows"]] == [p["bank"] for p in eligible][:5]
    assert any(b["type"] == "text" for b in startup)  # the note: options, profit without a loan

    loan = sections["loan"]["blocks"]
    assert loan[0]["type"] == "notice" and loan[0]["text"] != tr(lang, "summary.no_loan")
    summary_items = [tuple(i) for i in sections["summary"]["blocks"][0]["items"]]
    assert any(label == tr(lang, "startup.gap") for label, _ in summary_items)

    # The written fallback names the gap and the banks, and every figure passes the checker.
    assert eligible[0]["bank"] in texts["startup"] and eligible[0]["bank"] in texts["loan"]
    for section_id, text in texts.items():
        result = check_text(text, allowed)
        assert result.ok, (section_id, text, result.problems)


def test_the_plan_says_when_own_money_is_enough(client):
    payload = {
        "business_type": "cafe",
        "language": "en",
        "own_funds": 300 * MLN,
        "overrides": {
            "assumptions": {"startup_costs": [{"item": "startup_total", "amount": 275 * MLN}]}
        },
    }
    business_id = client.post("/api/businesses", json=payload).json()["business"]["id"]
    with db.session() as session:
        view = businesses.view(session, session.get(db.Business, business_id))
        texts = scripted.section_texts(view, "en")
    startup = {s["id"]: s for s in build_sections(view, "en")}["startup"]["blocks"]
    assert startup[-1]["text"] == tr("en", "startup.enough")
    assert "no loan is needed" in texts["startup"]
