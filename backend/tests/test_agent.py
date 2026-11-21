"""Agent runs without the network: tools and the example runner."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from test_api import DILNOZA

from app import db
from app.agent import definitions, runs, scripted
from app.agent.tools import ToolContext, call_tool
from app.config import get_settings
from app.events import events_after
from app.main import create_app
from app.plan.checker import check_text
from app.rules import load_benchmarks
from app.services import businesses, instant, plans


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    monkeypatch.setenv("APP_AGENT_MODE", "example")
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_DEADLINE_SECONDS", "30")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    # A developer's backend/.env must not switch these tests to a real provider.
    monkeypatch.setenv("APP_LLM_BASE_URL", "")
    monkeypatch.setenv("APP_LLM_API_KEY", "")
    get_settings.cache_clear()
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture
def cafe(client):
    return client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]


@pytest.fixture
def ctx(cafe):
    with db.session() as session:
        yield ToolContext(db=session, business=session.get(db.Business, cafe), lang="uz")


def event_types(business_id):
    with db.session() as session:
        return [e.type for e in events_after(session, business_id, 0, limit=500)]


# ---------------------------------------------------------------- tools


def test_get_plan_gives_the_agent_every_table(ctx):
    plan = call_tool(ctx, "get_plan", {})
    assert [s["id"] for s in plan["sections"]][:2] == ["summary", "business"]
    assert plan["headline"]["monthly_loan_payment"] == 7_846_571
    finance = next(s for s in plan["sections"] if s["id"] == "finance")
    assert "30 720 000" in finance["tables"]
    assert plan["owner_description"] == "Chilonzorda kichik kafe ochmoqchiman"


def test_update_assumptions_recalculates_and_reports_the_difference(ctx):
    result = call_tool(
        ctx, "update_assumptions", {"changes": {"assumptions": {"monthly_rent": 15_000_000}}}
    )
    assert result["changed"]
    assert result["before"]["expected_monthly_profit_before_loan"] == 30_720_000
    assert result["after"]["expected_monthly_profit_before_loan"] == 25_720_000
    view = businesses.view(ctx.db, ctx.business)
    assert view["inputs_source"] == "advisor"

    bad = call_tool(ctx, "update_assumptions", {"changes": {"assumptions": {"cogs_share": 3}}})
    assert bad["changed"] is False and bad["problems"]


def test_save_section_rejects_invented_numbers_and_explains(ctx):
    result = call_tool(
        ctx,
        "save_section",
        {"section_id": "loan", "markdown": "Oylik to'lov 8,34 mln so'm bo'ladi."},
    )
    assert result["saved"] is False
    assert result["rejected_numbers"][0]["raw"] == "8,34 mln"
    assert "save_section again" in result["how_to_fix"]

    ok = call_tool(
        ctx, "save_section", {"section_id": "loan", "markdown": "Oylik to'lov 7,85 mln so'm."}
    )
    assert ok == {"saved": True, "numbers_checked": 1}


def test_a_what_if_result_may_be_quoted_afterwards(ctx):
    text = "Kredit 48 oyga olinsa, oylik to'lov 6 520 367 so'm bo'ladi."
    assert (
        call_tool(ctx, "save_section", {"section_id": "loan", "markdown": text})["saved"] is False
    )
    what_if = call_tool(ctx, "what_if_loan", {"term_months": 48})
    assert what_if["monthly_payment"] == 6_520_367
    assert call_tool(ctx, "save_section", {"section_id": "loan", "markdown": text})["saved"]


def test_tax_what_if_for_another_legal_form(ctx):
    result = call_tool(ctx, "compare_tax_regimes", {"legal_form": "yatt"})
    assert result["legal_form"] == "yatt"
    assert result["cheapest"] == "turnover_tax"


def test_tool_errors_are_answers_not_exceptions(ctx):
    assert "Unknown tool" in call_tool(ctx, "launch_rocket", {})["error"]
    assert "Missing fields" in call_tool(ctx, "save_section", {"markdown": "x"})["error"]
    fact = call_tool(
        ctx,
        "record_fact",
        {"label": "x", "value": 5, "source_url": "ftp://nowhere", "quote": "q"},
    )
    assert fact["recorded"] is False
    with db.session() as session:
        calls = list(session.query(db.ToolCall).order_by(db.ToolCall.id))
        assert [c.ok for c in calls] == [False, False, False]


# ---------------------------------------------------------------- example runner


@pytest.mark.parametrize("business_type", sorted(load_benchmarks().types))
@pytest.mark.parametrize("lang", ["uz", "ru"])
@pytest.mark.parametrize("loan_amount", [0, 120_000_000])
def test_example_sentences_pass_the_number_checker(client, business_type, lang, loan_amount):
    """Every business type, both languages, with and without a loan."""
    payload = {"business_type": business_type, "own_funds": 60_000_000, "loan_amount": loan_amount}
    business_id = client.post("/api/businesses", json=payload).json()["business"]["id"]
    with db.session() as session:
        business = session.get(db.Business, business_id)
        allowed = plans.allowed_for(session, business, lang)
        texts = scripted.section_texts(businesses.view(session, business), lang)
    assert {"summary", "sales", "finance", "risks"} <= set(texts)
    assert ("loan" in texts) == bool(loan_amount)
    for section_id, text in texts.items():
        result = check_text(text, allowed)
        assert result.ok, (section_id, text, result.problems)


def test_example_run_fills_the_plan_and_reports_progress(client, cafe):
    response = client.post(f"/api/businesses/{cafe}/runs")
    assert response.status_code == 202
    assert response.json()["mode"] == "example"

    run = client.get(f"/api/businesses/{cafe}/runs/latest").json()["run"]
    assert run["status"] == "done", run

    plan = client.get(f"/api/businesses/{cafe}/plan").json()
    written = {s["id"] for s in plan["sections"] if s["narrative"]}
    assert written == {
        "summary", "business", "market", "sales", "operations", "staff",
        "startup", "finance", "taxes", "loan", "risks",
    }  # fmt: skip
    assert all(s["narrative"]["author"] == "agent" for s in plan["sections"] if s["narrative"])

    types = event_types(cafe)
    assert types.count("run.started") == 1
    assert types.count("run.step") == 4
    assert types.count("plan.section_saved") == 11
    assert types[-1] == "run.finished"
    assert "plan.section_rejected" not in types


def test_starting_twice_returns_the_run_in_progress(client, cafe):
    with db.session() as session:
        business = session.get(db.Business, cafe)
        running = db.AgentRun(business_id=cafe, kind="plan", mode="example", language="uz")
        session.add(running)
        session.commit()
        assert runs.start_plan_run(session, business, background=False).id == running.id


def test_chat_is_off_without_a_key(client, cafe):
    assert client.get("/api/meta/status").json() == {"ai_available": False}
    assert client.get(f"/api/businesses/{cafe}/chat").json() == {"available": False, "messages": []}
    assert client.post(f"/api/businesses/{cafe}/chat", json={"text": "Salom"}).status_code == 503


# ---------------------------------------------------------------- trusted sites


def test_trusted_sites():
    sites = definitions.trusted_sites()
    assert "lex.uz" in sites and "soliq.uz" in sites
    assert len(sites) == len(set(sites)) <= 64
    assert not any(s.startswith("www.") or "/" in s for s in sites)
    assert "siat.stat.uz" not in sites  # covered by stat.uz


# ---------------------------------------------------------------- market statistics


def test_market_statistics_become_quotable_facts(client, offline_stats):
    payload = DILNOZA | {"district": "Chilonzor tumani", "region": "Toshkent shahri"}
    cafe = client.post("/api/businesses", json=payload).json()["business"]["id"]
    stats = client.get(f"/api/businesses/{cafe}/market").json()
    assert stats["available"] and stats["district"]["name"] == "Chilonzor tumani"
    population = next(i for i in stats["indicators"] if i["key"] == "population")
    assert population["unit"] == "ming kishi"
    assert population["value_full"] == pytest.approx(population["value"] * 1000)

    text = "Tumanda " + f"{population['value']:.1f}".replace(".", ",") + " ming kishi yashaydi."
    with db.session() as session:
        ctx = ToolContext(db=session, business=session.get(db.Business, cafe), lang="uz")
        save = {"section_id": "market", "markdown": text}
        assert not call_tool(ctx, "save_section", save)["saved"]
        assert call_tool(ctx, "market_snapshot", {})["available"]
        assert call_tool(ctx, "save_section", save)["saved"]
    plan = client.get(f"/api/businesses/{cafe}/plan").json()
    assert any("siat.stat.uz" in f["source_url"] for f in plan["facts"])


def test_market_is_unavailable_for_an_unknown_place(client, cafe):
    assert client.get(f"/api/businesses/{cafe}/market").json()["available"] is False


def test_preview_and_places(client):
    result = client.post("/api/preview", json=DILNOZA).json()
    assert result["results"]["model"]["break_even_customers_per_day"] == 42.7
    assert client.post("/api/preview", json={"business_type": "x"}).status_code == 422
    regions = client.get("/api/meta/places").json()["regions"]
    tashkent = next(r for r in regions if r["code"] == "1726")
    assert any(d["names"]["uz"] == "Chilonzor tumani" for d in tashkent["districts"])


def test_example_run_writes_district_statistics_into_the_market_section(client, offline_stats):
    payload = DILNOZA | {"district": "Chilonzor tumani", "region": "Toshkent shahri"}
    cafe = client.post("/api/businesses", json=payload).json()["business"]["id"]
    assert client.post(f"/api/businesses/{cafe}/runs", json={}).status_code == 202
    assert client.get(f"/api/businesses/{cafe}/runs/latest").json()["run"]["status"] == "done"
    plan = client.get(f"/api/businesses/{cafe}/plan").json()
    market = next(s for s in plan["sections"] if s["id"] == "market")
    assert "263,7 ming kishi" in market["narrative"]["markdown"]
    assert {f["unit"] for f in plan["facts"]} >= {"kishi", "ta"}
