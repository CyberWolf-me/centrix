"""English, the third language: the API, the example writer, the AI prompts and the checker.

English writes a decimal point ("30.7 mln UZS") where Uzbek and Russian write a comma, and
may group thousands with commas ("1,296,000"). The checker must read both without letting
an invented English figure through, and without changing how it reads Uzbek and Russian.
"""

from __future__ import annotations

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from test_api import DILNOZA
from test_compat import answer, call, env  # noqa: F401 - env: the fake provider fixture
from test_site import CAFE, LAT, LON, write_geo

from app import db
from app.agent import compat, runs, scripted
from app.config import get_settings
from app.events import events_after
from app.main import create_app
from app.plan.checker import Allowed, check_text, extract_numbers
from app.plan.i18n import STRINGS
from app.services import businesses, instant

# ---------------------------------------------------------------- the checker


def values(text, lang="en"):
    return [(round(n.values[0], 6), n.percent) for n in extract_numbers(text, lang)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("The monthly payment is 7 846 571 UZS", [(7_846_571, False)]),
        ("The monthly payment is 7 846 571 UZS", [(7_846_571, False)]),
        ("profit of 30.7 mln UZS", [(30_700_000, False)]),
        ("profit of 30.72 million UZS", [(30_720_000, False)]),
        ("the limit is 5.28 bn UZS", [(5_280_000_000, False)]),
        ("the limit is 5.28 billion UZS", [(5_280_000_000, False)]),
        ("rent of 800 thousand UZS", [(800_000, False)]),
        ("rent of 800k UZS", [(800_000, False)]),
        ("a market of 2 trn UZS", [(2e12, False)]),
        ("a rate of 24.5%", [(24.5, True)]),
        ("a rate of 24 percent", [(24, True)]),
        ("42.7 customers a day", [(42.7, False)]),
        ("1,296,000 UZS", [(1_296_000, False)]),
        ("12,500 UZS", [(12_500, False)]),
        ("1,296,000.50 UZS", [(1_296_000.5, False)]),
        ("a loss of -5 949 071 UZS", [(5_949_071, False)]),
    ],
)
def test_reads_english_numbers(text, expected):
    assert values(text) == expected


def test_a_point_is_a_decimal_in_english_and_a_comma_stays_one_in_uzbek():
    assert values("1.5") == [(1.5, False)]
    assert values("1,5", "uz") == [(1.5, False)]
    assert values("1,5", "ru") == [(1.5, False)]
    # One comma before three digits groups thousands in English; in Uzbek it is ambiguous.
    (en,) = extract_numbers("7,846 UZS", "en")
    assert en.values == [7846]
    (uz,) = extract_numbers("7,846 so'm", "uz")
    assert uz.values == pytest.approx([7.846, 7846])
    # A point in English is never a thousands separator.
    (point,) = extract_numbers("7.846 mln UZS", "en")
    assert point.values == pytest.approx([7_846_000])


def test_uzbek_and_russian_reading_is_unchanged_by_default():
    assert values("Platyozh 7,85 млн сум", None) == [(7_850_000, False)]
    assert values("12,500 so'm", "uz") == [(12.5, False)]  # not a thousands group here
    assert extract_numbers("12,500 so'm") == extract_numbers("12,500 so'm", "ru")


def test_english_ranges_share_their_unit():
    assert values("a rate of 24–28%") == [(24, True), (28, True)]
    assert values("wages of 5 to 7 mln UZS") == [(5_000_000, False), (7_000_000, False)]


@pytest.mark.parametrize(
    "text",
    [
        "from 1 June 2026",
        "from June 1, 2026",
        "by the 15th of each month",
        "Article 461 of the Tax Code",
        "Decree PF-100 and Resolution No. 100",
        "by month 18, in year 2, step 3",
        "17.11.2026",
        "https://lex.uz/docs/8237115",
    ],
)
def test_english_dates_references_and_ordinals_are_not_numbers(text):
    assert [n for n in extract_numbers(text, "en") if n.values[0] < 1990] == []


ALLOWED = Allowed(
    plain=[7_846_571, 30_720_000, 200_000_000, 42.7, 52.2, 80, 36, 5_280_000_000, 1_296_000],
    percent=[24, 42.9, 24.5],
    lang="en",
)


@pytest.mark.parametrize(
    "text",
    [
        "The monthly payment is 7 846 571 UZS on a loan of 200 000 000 UZS over 36 months.",
        "The monthly payment is about 7.85 mln UZS.",
        "The monthly payment is about 7.8 mln UZS.",
        "The monthly payment is close to 8 mln UZS.",
        "The monthly payment is 7,846,571 UZS.",  # comma thousands, as the AI may write
        "Expected profit is 30.72 million UZS, that is 30.7 mln UZS.",
        "Break-even is 42.7 customers a day, 52.2 with the loan; 80 are expected.",
        "A yearly rate of 24%, own funds 42.9%, a margin of 24.5 percent.",
        "The limit is 5.28 bn UZS (from 1 June 2026, Decree PF-100).",
        "Payroll is 1,296,000 UZS.",
        "The plan has 3 scenarios and 12 sections.",
    ],
)
def test_accepts_english_numbers_from_the_calculations(text):
    result = check_text(text, ALLOWED)
    assert result.ok, result.problems


@pytest.mark.parametrize(
    ("text", "bad"),
    [
        ("The monthly payment is 8 340 000 UZS.", "8 340 000"),
        ("The monthly payment is 7 846 570 UZS.", "7 846 570"),  # one UZS off
        ("The monthly payment is about 7.9 mln UZS.", "7.9 mln"),  # rounded the wrong way
        ("The monthly payment is 7,846,570 UZS.", "7,846,570"),
        ("Expected profit is 35 million UZS.", "35 million"),
        ("A yearly rate of 22%.", "22%"),
        ("A margin of 24.4 percent.", "24.4 percent"),
        ("The market is worth 1.5 bn UZS.", "1.5 bn"),
        ("Rent is 900k UZS.", "900k"),
        ("We expect 95 customers a day.", "95"),
        ("Break-even is 42.1 customers a day.", "42.1"),
        # "1.296" is a decimal in English, not 1296 thousand: no such figure exists.
        ("Payroll is 1.296 mln UZS for 4 people, or 1.3 mln.", None),
    ],
)
def test_rejects_invented_english_numbers(text, bad):
    result = check_text(text, ALLOWED)
    if bad is None:
        assert result.ok, result.problems  # 1.296 mln and 1.3 mln are fair roundings
        return
    assert not result.ok
    assert [p.raw for p in result.problems] == [bad]


def test_the_language_of_the_allowed_set_is_used_by_default():
    # "1,296" read the English way is 1296, which is not allowed here; in Uzbek it is 1.296.
    allowed_en = Allowed(plain=[1.296], lang="en")
    allowed_uz = Allowed(plain=[1.296])
    assert not check_text("1,296 times", allowed_en).ok
    assert check_text("1,296 marta", allowed_uz).ok
    assert check_text("1,296 marta", allowed_en, lang="uz").ok


# ---------------------------------------------------------------- the API and the example run


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    monkeypatch.setenv("APP_AGENT_MODE", "example")
    monkeypatch.setenv("APP_EXAMPLE_STEP_SECONDS", "0")
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "false")
    monkeypatch.setenv("APP_LLM_BASE_URL", "")
    monkeypatch.setenv("APP_LLM_API_KEY", "")
    get_settings.cache_clear()
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c
    get_settings.cache_clear()


def events_of(bid: str, type: str) -> list[dict]:
    with db.session() as session:
        return [e.payload for e in events_after(session, bid, 0, limit=500) if e.type == type]


def test_a_business_can_be_created_in_english(client):
    response = client.post("/api/businesses", json=DILNOZA | {"language": "en"})
    assert response.status_code == 201
    business = response.json()["business"]
    assert business["language"] == "en"
    assert set(business["place"]) == {"uz", "ru", "en"}
    assert client.post("/api/businesses", json=DILNOZA | {"language": "fr"}).status_code == 422


def test_strings_have_an_english_bundle_with_the_same_keys(client):
    bundles = client.get("/api/meta/strings").json()
    assert set(bundles) == {"uz", "ru", "en"}
    assert set(bundles["en"]) == set(bundles["uz"]) == set(STRINGS)
    assert all(isinstance(v, str) and v for v in bundles["en"].values())


def test_places_and_business_types_have_english_names(client):
    regions = client.get("/api/meta/places").json()["regions"]
    tashkent = next(r for r in regions if r["code"] == "1726")
    assert tashkent["names"]["en"] == "Tashkent city"
    yunusabad = next(d for d in tashkent["districts"] if d["code"] == "1726266")
    assert yunusabad["names"]["en"] == "Yunusabad district"
    assert all(set(d["names"]) == {"uz", "ru", "en"} for r in regions for d in r["districts"])

    types = client.get("/api/meta/business-types").json()["types"]
    cafe = next(t for t in types if t["key"] == "cafe")
    assert cafe["names"]["en"] == "Cafe"
    assert all(t["names"].get("en") for t in types)


def test_an_example_run_in_english_writes_english(client, offline_stats):
    payload = DILNOZA | {"district": "Chilonzor tumani", "region": "Toshkent shahri"}
    bid = client.post("/api/businesses", json=payload).json()["business"]["id"]  # an Uzbek owner
    # The web sends the interface language with the run.
    assert client.post(f"/api/businesses/{bid}/runs", json={"lang": "en"}).status_code == 202
    run = client.get(f"/api/businesses/{bid}/runs/latest").json()["run"]
    assert (run["status"], run["mode"], run["language"]) == ("done", "example", "en")
    assert run["detail"] == scripted._t("en", "done")

    (started,) = events_of(bid, "run.started")
    assert started["steps"][0]["label"] == "Going through your numbers"
    assert started["lang"] == "en"  # the screen may be in another language than the run
    lines = [a["text"] for a in events_of(bid, "run.activity")]
    assert "Reading the results of the calculations" in lines
    assert any(line.startswith("stat.uz: Resident population") for line in lines)
    assert any(line.startswith("Checked ") for line in lines)
    assert any("district's statistics and typical figures" in line for line in lines)
    assert not any("example mode" in line.lower() or "without ai" in line.lower() for line in lines)

    saved = events_of(bid, "plan.section_saved")
    assert saved and all(s["language"] == "en" for s in saved)
    plan = client.get(f"/api/businesses/{bid}/plan?lang=en").json()
    assert plan["language"] == "en" and plan["business_type"] == "Cafe"
    text = {s["id"]: s["narrative"]["markdown"] for s in plan["sections"] if s["narrative"]}
    assert "In the expected scenario" in text["sales"]
    assert "263.7 thousand people" in text["market"]
    assert "break-even point is 42.7 customers a day" in text["finance"]
    # The Uzbek plan is untouched by the English run.
    uz = client.get(f"/api/businesses/{bid}/plan?lang=uz").json()
    assert not any(s["narrative"] for s in uz["sections"])


def test_the_example_runner_writes_english_figures_with_a_point(client):
    bid = client.post("/api/businesses", json=DILNOZA | {"language": "en"}).json()["business"]
    with db.session() as session:
        view = businesses.view(session, session.get(db.Business, bid["id"]))
    texts = scripted.section_texts(view, "en")
    assert "42.7" in texts["finance"] and "42,7" not in texts["finance"]
    assert "35%" in texts["operations"]
    assert "24%" in texts["loan"]


def test_the_site_in_english(client, tmp_path, monkeypatch):
    monkeypatch.setenv("APP_GEO_DIR", str(write_geo(tmp_path / "geo")))
    bid = client.post("/api/businesses", json=CAFE | {"language": "en"}).json()["business"]["id"]
    site = client.put(
        f"/api/businesses/{bid}/site/point", json={"lat": LAT, "lon": LON}, params={"lang": "en"}
    ).json()
    assert site["competitors"]["headline"] == "Competitors within 500 m: at least 3"
    assert site["residents"]["headline"].startswith("People living within 500 m: about")
    assert site["complements"]["headline"].startswith("Places that bring customers within 500 m")
    assert {c["code"] for c in site["caveats"]} >= {"minimum", "no_verdict"}
    assert all(c["text"].isascii() or "’" in c["text"] for c in site["caveats"])
    assert any(c["name"] == "café" for c in site["competitors"]["categories"])

    around = client.get(
        "/api/meta/around", params={"type": "cafe", "lat": LAT, "lon": LON, "lang": "en"}
    ).json()
    assert around["competitors"]["headline"] == "Competitors within 500 m: at least 3"

    # The figures recorded for the plan carry English labels and units.
    plan = client.get(f"/api/businesses/{bid}/plan?lang=en").json()
    units = {
        f["unit"] for f in plan["facts"] if f["label"].startswith(("Competitors", "Residents"))
    }
    assert units == {"places", "people"}

    # The run opens on the map in English.
    assert client.post(f"/api/businesses/{bid}/runs", json={"lang": "en"}).status_code == 202
    first = events_of(bid, "run.activity")[0]
    assert first["topic"] == "site"
    assert first["text"] == "I'm looking at the map around your spot. " + (
        "Competitors within 500 m: at least 3."
    )


# ---------------------------------------------------------------- the AI runner


def test_an_english_ai_run_is_asked_for_english_and_checked_the_english_way(env):  # noqa: F811
    cafe = env.client.post("/api/businesses", json=DILNOZA | {"language": "en"}).json()
    cafe = cafe["business"]["id"]
    with db.session() as session:
        texts = scripted.section_texts(
            businesses.view(session, session.get(db.Business, cafe)), "en"
        )

    def after_rejection(body):
        result = json.loads(body["messages"][-1]["content"])
        assert result["saved"] is False and result["rejected_numbers"][0]["raw"] == "9.11 mln"
        saves = [
            call(f"s{n}", "save_section", section_id=section_id, markdown=text)
            for n, (section_id, text) in enumerate(texts.items())
        ]
        # The AI may group thousands with commas in English: that is accepted too.
        saves.append(
            call("s99", "save_section", section_id="loan", markdown="The payment is 7,846,571 UZS.")
        )
        return answer(None, *saves)

    env.fake.script = [
        answer("I'm reading your numbers.", call("c1", "get_plan")),
        answer(
            None,
            call("c2", "save_section", section_id="loan", markdown="The payment is 9.11 mln UZS."),
        ),
        after_rejection,
        answer("The plan is ready."),
    ]
    with db.session() as session:
        run = runs.start_plan_run(session, session.get(db.Business, cafe), background=False)
        assert (run.language, run.status) == ("en", "done")

    first = env.fake.requests[0].body["messages"]
    assert "Uzbek in Latin script, Russian, or English" in first[0]["content"]
    task = first[1]["content"]
    assert task.startswith("Write the text of the business plan for this business in English.")
    assert '"language": "English"' in task and "7.85 mln UZS" in task

    lines = [p["text"] for t, p in _events(cafe) if t == "run.activity"]
    assert "I'm reading your numbers." in lines
    assert "Reading the results of the calculations" in lines
    assert "The check did not accept some figures (1): fixing them" in lines
    assert any(line.startswith("Writing “") for line in lines)


def test_english_chat_context_and_language(env):  # noqa: F811
    with db.session() as session:
        business = session.get(db.Business, env.cafe)
        ctx = compat.ToolContext(db=session, business=business, lang="en", run_id=None)
        system = compat._chat_system(ctx)
    assert '"interface_language": "English"' in system
    assert "Uzbek in Latin script, Russian or English" in system


def _events(cafe):
    with db.session() as session:
        return [(e.type, e.payload) for e in events_after(session, cafe, 0, limit=500)]
