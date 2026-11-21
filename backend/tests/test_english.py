"""The plan in English: every text has an English version, numbers take a decimal point."""

import re
from datetime import date

import pytest
from fastapi.testclient import TestClient
from test_api import DILNOZA

from app import db
from app.main import create_app
from app.plan import fmt
from app.plan.i18n import MONTHS, STRINGS, tr
from app.plan.render import compact, render_html
from app.plan.skeleton import SECTION_IDS
from app.services import instant, plans

NBSP = " "
CYRILLIC = re.compile(r"[Ѐ-ӿ]")
# Words that only the Uzbek or Russian plan would use.
UZBEK = re.compile(r"\b(so[‘'`]m|oy|yil|kuniga|mijoz|mln so|ming|jami|Kredit|Soliq|holat)\b")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture
def cafe(client):
    payload = DILNOZA | {"district": "Chilonzor tumani", "region": "Toshkent shahri"}
    return client.post("/api/businesses", json=payload).json()["business"]["id"]


def section(plan, section_id):
    return next(s for s in plan["sections"] if s["id"] == section_id)


def cells(sec):
    out = [sec["title"]]
    for block in sec["blocks"]:
        out.append(block.get("text", ""))
        out.append(block.get("title") or "")
        out.extend(block.get("columns", []))
        for item in block.get("items", []):
            out.extend([item] if isinstance(item, str) else item)
        for row in block.get("rows", []):
            out.extend(row)
    return [c.replace(NBSP, " ") for c in out]


def test_every_string_has_english():
    for key, texts in STRINGS.items():
        assert len(texts) == 3, key
        uz, ru, en = texts
        assert en.strip(), key
        assert not CYRILLIC.search(en), key
        # Placeholders are the same in all three languages.
        names = set(re.findall(r"{(\w+)}", uz))
        assert set(re.findall(r"{(\w+)}", ru)) == names, key
        assert set(re.findall(r"{(\w+)}", en)) == names, key
    assert tr("en", "unit.uzs") == "UZS"
    assert tr("en", "fin.break_even", n="42.7") == "Break-even point: 42.7 customers a day"
    assert len(MONTHS["en"]) == 12


def test_english_numbers_and_dates():
    assert fmt.number(42.66, 1, "en") == "42.7"
    assert fmt.number(42.66, 1) == "42,7"  # Uzbek stays as it was
    assert fmt.number(1_296_000, 0, "en") == f"1{NBSP}296{NBSP}000"
    assert fmt.money(7_846_571, "en") == f"7{NBSP}846{NBSP}571{NBSP}UZS"
    assert fmt.percent(0.245, 1, "en") == "24.5%"
    assert fmt.rate(0.2275, "en") == "22.75%"
    assert fmt.day_of_year(282, 2026, "en") == "9 October"
    assert fmt.day_of_year(282, 2026, "uz") == "9-oktabr"
    assert fmt.long_date("2026-11-18", "en") == "18 November 2026"
    assert fmt.long_date("2026-11-18", "ru") == "18 ноября 2026 г."
    assert fmt.short_date("2026-11-18", "en") == "18 November 2026"
    assert compact(30_720_000, "en") == ("30.7", f"mln{NBSP}UZS")
    assert compact(1_500_000_000, "en")[1] == f"bn{NBSP}UZS"
    assert compact(200_000_000, "en")[0] == "200"


def test_english_plan_has_english_wording(client, cafe):
    plan = client.get(f"/api/businesses/{cafe}/plan", params={"lang": "en"}).json()
    assert plan["language"] == "en"
    assert plan["title"] == "Business plan"
    assert [s["id"] for s in plan["sections"]] == list(SECTION_IDS)
    assert section(plan, "taxes")["title"] == "Taxes"

    summary = cells(section(plan, "summary"))
    assert "200 000 000 UZS" in summary  # loan
    assert "7 846 571 UZS" in summary  # monthly payment
    assert "42.7" in summary  # break-even customers a day, with a decimal point
    assert "42.9%" in summary  # own share
    finance = cells(section(plan, "finance"))
    assert "-5 949 071 UZS" in finance
    assert "With the loan payment: 52.2 customers a day" in finance

    # Nothing in the tables is left in Uzbek or Russian (the owner's own words aside).
    for sec in plan["sections"]:
        if sec["id"] in ("business",):
            continue
        for cell in cells(sec):
            assert not CYRILLIC.search(cell), (sec["id"], cell)
            assert not UZBEK.search(cell), (sec["id"], cell)


def test_english_html_renders(client, cafe):
    html = client.get(f"/api/businesses/{cafe}/plan.html", params={"lang": "en"}).text
    assert '<html lang="en">' in html
    assert html.count("<section") == 12
    assert f"7{NBSP}846{NBSP}571{NBSP}UZS" in html
    assert "17 November 2026" in html  # the cover's date
    assert "Contents" in html and "End of document" in html
    assert html.count('class="chart"') == 2
    assert "mln" in html
    body = re.sub(r"<style>.*?</style>", "", html, flags=re.DOTALL)
    assert not CYRILLIC.search(body.replace("Toshkent", ""))


def test_every_english_table_number_passes_the_checker(client, cafe):
    from app.plan.checker import check_text

    with db.session() as session:
        business = session.get(db.Business, cafe)
        allowed = plans.allowed_for(session, business, "en")
        plan = plans.plan_view(session, business, "en")
        rendered = render_html(plan)
    assert "UZS" in rendered
    for sec in plan["sections"]:
        result = check_text("\n".join(cells(sec)), allowed)
        assert result.ok, (sec["id"], result.problems)
