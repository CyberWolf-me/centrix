"""A kind of business the owner names ("Something else": a private clinic).

Classified by one (fake) model call into names, an activity and map categories; created as
business_type "custom" with its profile; the owner's figures are used as given, figures left
to Centrix fall back to a rough profile our own code computes; the map, the suggestions, the
plan, the example runner and research all work with it.
"""

from __future__ import annotations

from datetime import date
from statistics import median

import pytest
from fastapi.testclient import TestClient

from app import db
from app.agent import classify, extract, scripted
from app.agent.tools import ToolContext, call_tool, custom_brief
from app.config import REPO_ROOT, get_settings
from app.main import create_app
from app.market import places
from app.plan.checker import check_text
from app.plan.i18n import tr
from app.plan.skeleton import build_sections
from app.rules import load_benchmarks
from app.rules.profile import CATEGORIES, rough_figures
from app.services import businesses, instant, plans

REAL_GEO = REPO_ROOT / "geo"
CHILONZOR = "1726294"
POINT = {"lat": 41.2756, "lon": 69.2034}
needs_map = pytest.mark.skipif(
    not (REAL_GEO / places.PLACES_FILE).is_file(), reason="no map data in geo/"
)

LICENCE = {
    "uz": "Sog'liqni saqlash vazirligining tibbiy litsenziyasi kerak.",
    "ru": "Нужна медицинская лицензия Министерства здравоохранения.",
    "en": "A medical licence from the Ministry of Health is required.",
}
CLINIC = {
    "text": "private clinic",
    "names": {"uz": "Xususiy klinika", "ru": "Частная клиника", "en": "Private clinic"},
    "activity": "services",
    "competitors": ["clinic", "dentist", "diagnostics_lab"],
    "complements": ["pharmacy"],
    "notes": [LICENCE],
    "closest": "pharmacy",
}
# What a model might answer: categories the map does not have, a repeat, a note with a figure.
RAW_CLINIC = {
    "reject": None,
    "same": None,
    "names": CLINIC["names"],
    "activity": "services",
    "competitors": ["clinic", "hospital", "dentist", "clinic", "diagnostics_lab"],
    "complements": ["pharmacy", "clinic", "shopping_mall"],
    "notes": [
        LICENCE,
        {"uz": "Litsenziya 30 kun", "ru": "Лицензия за 30 дней", "en": "Licence in 30 days"},
    ],
    "closest": "pharmacy",
}


@pytest.fixture(autouse=True)
def empty_cache():
    classify._cache.clear()
    yield
    classify._cache.clear()


@pytest.fixture
def model(monkeypatch):
    """A fake model: answers with `model.answer`, counts the calls."""

    class Fake:
        answer: dict = RAW_CLINIC
        calls = 0

        def __call__(self, system: str, text: str, max_tokens: int = 900) -> dict:
            Fake.calls += 1
            return self.answer

    fake = Fake()
    monkeypatch.setattr(extract, "ask_json", fake)
    return fake


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 18))
    monkeypatch.setenv("APP_AGENT_MODE", "example")
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_DEADLINE_SECONDS", "30")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    monkeypatch.setenv("APP_LLM_BASE_URL", "")
    monkeypatch.setenv("APP_LLM_API_KEY", "")
    get_settings.cache_clear()
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c
    get_settings.cache_clear()


def create(client, find_out=(), lang="uz", **extra) -> dict:
    payload = {
        "business_type": "custom",
        "custom": CLINIC,
        "find_out": list(find_out),
        "language": lang,
        "own_funds": 200_000_000,
        "loan_amount": 0,
        "region": "Toshkent shahri",
        "district": "Chilonzor tumani",
        "overrides": {
            "assumptions": {
                "avg_check": 250_000,
                "customers_per_day": {"bad": 17, "expected": 30, "good": 41},
                "startup_costs": [{"item": "startup_total", "amount": 400_000_000}],
            }
        },
        **extra,
    }
    response = client.post("/api/businesses", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------- classify


def test_classify_keeps_only_the_maps_categories_and_no_figures(model):
    out = classify.classify_business("Private clinic", "en")
    assert out["ok"] is True and out["same"] is None
    profile = out["profile"]
    assert profile["competitors"] == ["clinic", "dentist", "diagnostics_lab"]
    assert profile["complements"] == ["pharmacy"]  # never also a competitor, never unknown
    assert set(profile["competitors"] + profile["complements"]) <= CATEGORIES
    assert profile["activity"] == "services"
    assert profile["closest"] == "pharmacy"
    assert profile["notes"] == [LICENCE]  # the note with a figure is dropped
    assert profile["names"]["ru"] == "Частная клиника"
    assert "clinic, dentist, laboratory" in out["say"]["en"]
    assert "medical licence" in out["say"]["en"]
    assert set(out["say"]) == {"uz", "ru", "en"}


def test_classify_falls_back_safely_on_a_poor_answer(model):
    model.answer = {
        "names": {"en": "Wedding hall"},
        "activity": "party",
        "competitors": "cafe",
        "notes": "none",
        "closest": "spaceport",
    }
    profile = classify.classify_business("wedding hall", "en")["profile"]
    assert profile["names"] == {"uz": "Wedding hall", "ru": "Wedding hall", "en": "Wedding hall"}
    assert profile["activity"] == "services"
    assert profile["competitors"] == [] and profile["notes"] == [] and profile["closest"] is None
    say = classify.classify_business("wedding hall", "en")["say"]["en"]
    assert "can't count competitors" in say


@pytest.mark.parametrize("text", ["", "  ", "x", "12345", "?!"])
def test_empty_or_nonsense_text_is_turned_away_without_a_model_call(model, text):
    out = classify.classify_business(text, "en")
    assert out["ok"] is False and out["reason"] == "nonsense"
    assert model.calls == 0
    assert out["say"]["en"]


@pytest.mark.parametrize("text", ["narkotik savdosi", "казино", "online casino", "weapons shop"])
def test_harmful_business_is_turned_away_before_the_model(model, text):
    out = classify.classify_business(text, "ru")
    assert out == classify._reject("harmful")
    assert model.calls == 0


@pytest.mark.parametrize("reason", ["harmful", "illegal", "nonsense"])
def test_the_models_refusal_is_kept(model, reason):
    model.answer = {"reject": reason}
    out = classify.classify_business("selling stolen phones", "uz")
    assert out["ok"] is False
    assert out["reason"] == ("nonsense" if reason == "nonsense" else "harmful")
    assert "profile" not in out


def test_one_of_our_types_is_named_as_such(model):
    model.answer = {"same": "pharmacy", "names": {"en": "Drugstore"}}
    out = classify.classify_business("drugstore", "en")
    assert out["ok"] is True and out["same"] == "pharmacy" and "profile" not in out


def test_the_endpoint_caches_by_normalised_text(client, model):
    first = client.post(
        "/api/meta/classify-business", json={"text": "Private  clinic!", "lang": "en"}
    )
    second = client.post(
        "/api/meta/classify-business", json={"text": "private clinic", "lang": "ru"}
    )
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert model.calls == 1


def test_the_endpoint_without_a_model_is_unavailable(client, monkeypatch):
    def down(*args, **kwargs):
        raise extract.ExtractUnavailable("no model is configured")

    monkeypatch.setattr(extract, "ask_json", down)
    response = client.post("/api/meta/classify-business", json={"text": "tailoring workshop"})
    assert response.status_code == 503


def test_voice_names_a_kind_that_is_not_ours():
    said = "I want to open a private clinic in Chilanzar"
    raw = {"custom_text": {"value": "private clinic", "heard": "a private clinic"}}
    fields, heard = extract.check(raw, said)
    assert fields["custom_text"] == "private clinic" and heard["custom_text"] == "a private clinic"
    assert "private clinic" in extract.say(fields, "en")
    # One of our types wins; words that were not said are dropped.
    both = {**raw, "type": {"value": "pharmacy", "heard": "a private clinic"}}
    assert "custom_text" not in extract.check(both, said)[0]
    unsaid = {"custom_text": {"value": "wedding hall", "heard": "a wedding hall"}}
    assert extract.check(unsaid, said) == ({}, {})


# ---------------------------------------------------------------- the business


def test_a_custom_business_uses_the_owners_figures(client):
    view = create(client)
    business = view["business"]
    assert business["business_type"] == "custom"
    assert business["type_names"]["en"] == "Private clinic"
    assert business["custom"]["competitors"] == ["clinic", "dentist", "diagnostics_lab"]
    assert {k: v["source"] for k, v in business["custom"]["figures"].items()} == {
        "avg_check": "owner",
        "customers_per_day": "owner",
        "startup_cost": "owner",
    }
    a = view["inputs"]["assumptions"]
    assert a["activity"] == "services"  # the tax rules see a service business
    assert a["avg_check"] == 250_000
    assert a["customers_per_day"]["expected"] == 30
    assert view["results"]["model"]["funding"]["startup_total"] == 400_000_000
    assert view["results"]["needed"]["gap"] == 200_000_000
    assert view["results"]["loans"]["for_gap"] is True
    assert view["results"]["benchmark"]["rough"] is True


def test_figures_left_to_centrix_are_the_rough_profile_and_say_so(client):
    view = create(client, find_out=["avg_check", "customers_per_day", "startup_cost"])
    rough = rough_figures("services")
    same = [t for t in load_benchmarks().types.values() if t.activity == "services"]
    assert rough["avg_check"][0] == round(median(t.avg_check[0] for t in same))
    a = view["inputs"]["assumptions"]
    assert a["avg_check"] == rough["avg_check"][0]  # the owner's 250 000 is ignored
    assert a["customers_per_day"]["expected"] == rough["customers_per_day"][0]
    middle = (rough["startup_cost"].low + rough["startup_cost"].high) // 2
    assert a["startup_costs"] == [{"item": "startup_total", "amount": middle}]
    figures = view["business"]["custom"]["figures"]
    assert {v["source"] for v in figures.values()} == {"rough"}
    bench = view["results"]["benchmark"]
    assert bench["rough"] is True and bench["source"].startswith("rough")


def test_the_owner_editing_a_figure_makes_it_theirs(client):
    view = create(client, find_out=["avg_check"])
    business_id = view["business"]["id"]
    view = client.patch(
        f"/api/businesses/{business_id}/inputs", json={"assumptions": {"avg_check": 300_000}}
    ).json()
    assert view["business"]["custom"]["figures"]["avg_check"]["source"] == "owner"


def test_a_custom_business_needs_its_profile_and_valid_categories(client):
    assert client.post("/api/businesses", json={"business_type": "custom"}).status_code == 422
    bad = {**CLINIC, "competitors": ["clinic", "hospital"], "names": {"en": "Clinic"}}
    view = client.post("/api/businesses", json={"business_type": "custom", "custom": bad}).json()
    assert view["business"]["custom"]["competitors"] == ["clinic"]


def test_preview_works_for_a_custom_kind(client):
    draft = {
        "business_type": "custom",
        "custom": CLINIC,
        "find_out": ["customers_per_day"],
        "own_funds": 100_000_000,
        "overrides": {"assumptions": {"avg_check": 250_000}},
    }
    body = client.post("/api/preview", json=draft).json()
    assert body["inputs"]["assumptions"]["avg_check"] == 250_000
    assert body["results"]["benchmark"]["rough"] is True


def test_a_database_from_before_gets_the_new_column(tmp_path):
    import sqlite3

    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as con:
        con.execute(
            "CREATE TABLE business (id VARCHAR(24) PRIMARY KEY, created_at DATETIME, "
            "language VARCHAR(8), description TEXT, business_type VARCHAR(40), "
            "stage VARCHAR(12), region VARCHAR(80), district VARCHAR(80), lat FLOAT, lon FLOAT)"
        )
        con.execute("INSERT INTO business (id, business_type) VALUES ('old', 'cafe')")
    engine = db.init_engine(f"sqlite:///{path}")
    with engine.connect() as con:
        columns = {row[1] for row in con.exec_driver_sql("PRAGMA table_info(business)")}
        assert "custom_type" in columns
        assert con.exec_driver_sql("SELECT business_type FROM business").scalar() == "cafe"
    db.init_engine(f"sqlite:///{path}")  # a second start changes nothing
    engine.dispose()


# ---------------------------------------------------------------- the map


@pytest.fixture
def map_client(client, monkeypatch):
    monkeypatch.setenv("APP_GEO_DIR", str(REAL_GEO))
    places._load.cache_clear()
    yield client
    places._load.cache_clear()


CATS = "competitors=clinic,dentist,diagnostics_lab,hospital&complements=pharmacy"


@needs_map
def test_around_counts_the_custom_kinds_competitors(map_client):
    url = f"/api/meta/around?type=custom&{CATS}&lat={POINT['lat']}&lon={POINT['lon']}&lang=en"
    body = map_client.get(url + "&detail=true").json()
    assert body["covered"] is True and body["competitors_countable"] is True
    kinds = [c["key"] for c in body["competitors"]["categories"]]
    assert kinds == ["clinic", "dentist", "diagnostics_lab"]
    assert body["competitors"]["count"] == sum(
        c["count"] for c in body["competitors"]["categories"]
    )

    none = f"/api/meta/around?type=custom&lat={POINT['lat']}&lon={POINT['lon']}&lang=en"
    body = map_client.get(none).json()
    assert body["competitors_countable"] is False and body["competitors"]["count"] == 0
    assert map_client.get(none.replace("custom", "spaceport")).status_code == 422


@needs_map
@pytest.mark.parametrize("district", [CHILONZOR, "all"])
def test_suggest_works_for_a_custom_kind(map_client, district):
    url = f"/api/meta/suggest?type=custom&{CATS}&district={district}&lang=uz"
    body = map_client.get(url).json()
    assert body["available"] is True and len(body["spots"]) == 3
    assert body["scope"] == ("city" if district == "all" else "district")


@needs_map
def test_the_saved_spot_and_the_plan_use_the_custom_competitors(map_client):
    business_id = create(map_client, lang="en")["business"]["id"]
    site = map_client.put(f"/api/businesses/{business_id}/site/point?lang=en", json=POINT).json()
    assert site["status"] == "ok" and site["competitors_countable"] is True
    assert {c["key"] for c in site["competitors"]["categories"]} == {
        "clinic",
        "dentist",
        "diagnostics_lab",
    }
    plan = map_client.get(f"/api/businesses/{business_id}/plan?lang=en").json()
    market = next(s for s in plan["sections"] if s["id"] == "market")
    title = tr("en", "market.site_title", radius="500")
    kv = next(b for b in market["blocks"] if b["type"] == "kv" and b["title"] == title)
    assert "clinic, dentist, laboratory" in kv["items"][0][0]


# ---------------------------------------------------------------- the plan


@pytest.mark.parametrize("lang", ["uz", "ru", "en"])
def test_the_plan_names_the_kind_and_where_each_figure_comes_from(client, lang):
    business_id = create(client, find_out=["customers_per_day"], lang=lang)["business"]["id"]
    with db.session() as session:
        business = session.get(db.Business, business_id)
        view = businesses.view(session, business)
        plan = plans.plan_view(session, business, lang)
    assert plan["business_type"] == CLINIC["names"][lang]
    sections = {s["id"]: s for s in build_sections(view, lang)}
    summary = dict(tuple(i) for i in sections["summary"]["blocks"][0]["items"])
    assert summary[tr(lang, "summary.type")] == CLINIC["names"][lang]
    market = sections["market"]["blocks"]
    sources = next(b for b in market if b["title"] == tr(lang, "market.sources_title"))
    rows = dict(tuple(i) for i in sources["items"])
    assert rows[tr(lang, "market.figure.avg_check")] == tr(lang, "market.from_owner")
    assert rows[tr(lang, "market.figure.customers_per_day")] == tr(lang, "market.from_rough")
    good = next(b for b in market if b["type"] == "list")
    assert good["title"] == tr(lang, "market.good_to_know") and good["items"] == [LICENCE[lang]]
    assert not any(b.get("title") == tr(lang, "market.benchmark_title") for b in market)
    appendix = sections["appendix"]["blocks"][1]["rows"]
    assert [tr(lang, "app.benchmarks"), tr(lang, "app.benchmarks_custom")] in appendix


@pytest.mark.parametrize("lang", ["uz", "ru", "en"])
def test_the_example_runner_writes_a_checked_plan_for_a_custom_kind(client, lang):
    find_out = ["avg_check", "customers_per_day", "startup_cost"]
    business_id = create(client, find_out=find_out, lang=lang)["business"]["id"]
    assert (
        client.post(f"/api/businesses/{business_id}/runs", json={"lang": lang}).status_code == 202
    )
    run = client.get(f"/api/businesses/{business_id}/runs/latest").json()["run"]
    assert run["status"] == "done", run
    plan = client.get(f"/api/businesses/{business_id}/plan?lang={lang}").json()
    written = {s["id"]: s["narrative"]["markdown"] for s in plan["sections"] if s["narrative"]}
    assert {"summary", "market", "sales", "finance", "startup", "risks"} <= set(written)
    assert CLINIC["names"][lang].lower() in written["summary"].lower()
    with db.session() as session:
        view = businesses.view(session, session.get(db.Business, business_id))
    rough = scripted._t(lang, "market.rough", low="", high="")[:20]
    assert written["market"].startswith(rough)
    assert scripted.section_texts(view, lang)["market"] in written["market"]


# ---------------------------------------------------------------- research


def test_research_sets_only_figures_left_to_centrix_from_a_recorded_fact(client):
    business_id = create(client, find_out=["avg_check", "startup_cost"], lang="en")["business"][
        "id"
    ]
    with db.session() as session:
        business = session.get(db.Business, business_id)
        ctx = ToolContext(db=session, business=business, lang="en")
        assert "set_figure_from_fact" in custom_brief(ctx, web=True)
        assert "avg_check, startup_cost" in custom_brief(ctx, web=True)
        plan = call_tool(ctx, "get_plan", {})
        assert plan["custom_business"]["left_to_you"] == ["avg_check", "startup_cost"]

        fact = plans.record_fact(
            session,
            business,
            label="Consultation at a private clinic in Tashkent",
            value=180_000,
            unit="so'm",
            source_url="https://med.uz/prices",
            quote="A consultation costs 180 000 so'm.",
        )
        out = call_tool(ctx, "set_figure_from_fact", {"figure": "avg_check", "fact_id": fact.id})
        assert out["set"] is True, out
        view = businesses.view(session, business)
        assert view["inputs"]["assumptions"]["avg_check"] == 180_000
        source = view["business"]["custom"]["figures"]["avg_check"]
        assert source["source"] == "research" and source["url"] == "https://med.uz/prices"
        sections = {s["id"]: s for s in build_sections(view, "en")}
        rows = dict(
            tuple(i)
            for b in sections["market"]["blocks"]
            if b.get("title") == tr("en", "market.sources_title")
            for i in b["items"]
        )
        assert rows["Average bill"] == "from research: med.uz"

        # The owner's own figure, an implausible one, an unknown fact: all refused.
        refused = [
            {"figure": "customers_per_day", "fact_id": fact.id},  # the owner gave it
            {"figure": "startup_cost", "fact_id": fact.id},  # 180 000 is no start-up cost
            {"figure": "avg_check", "fact_id": 99_999},
            {"figure": "rent", "fact_id": fact.id},
        ]
        for args in refused:
            assert call_tool(ctx, "set_figure_from_fact", args)["set"] is False, args
        # A text quoting the figure passes the number checker.
        allowed = plans.allowed_for(session, business, "en")
        assert check_text("The average bill is 180 000 UZS (med.uz).", allowed).ok


def test_set_figure_is_refused_for_our_own_types(client):
    from test_api import DILNOZA

    business_id = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
    with db.session() as session:
        ctx = ToolContext(db=session, business=session.get(db.Business, business_id), lang="uz")
        assert custom_brief(ctx, web=True) == ""
        assert (
            call_tool(ctx, "set_figure_from_fact", {"figure": "avg_check", "fact_id": 1})["set"]
            is False
        )
