"""The plan document: tables from the calculators, checked text, HTML and PDF."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from test_api import DILNOZA

from app import db
from app.main import create_app
from app.plan.checker import check_text
from app.plan.render import PdfUnavailable, _grouped, compact, render_html, render_pdf, tidy
from app.plan.skeleton import SECTION_IDS
from app.services import instant, plans

NBSP = " "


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
    """All table and list text of a section, with plain spaces."""
    out = []
    for block in sec["blocks"]:
        out.append(block.get("text", ""))
        for item in block.get("items", []):
            out.extend([item] if isinstance(item, str) else item)
        for row in block.get("rows", []):
            out.extend(row)
    return [c.replace(NBSP, " ") for c in out]


def test_plan_has_all_sections_in_both_languages(client, cafe):
    for lang, title in (("uz", "Biznes-reja"), ("ru", "Бизнес-план")):
        plan = client.get(f"/api/businesses/{cafe}/plan", params={"lang": lang}).json()
        assert plan["title"] == title
        assert [s["id"] for s in plan["sections"]] == list(SECTION_IDS)
        assert [s["number"] for s in plan["sections"]] == list(range(1, 13))
        assert all(s["blocks"] and s["narrative"] is None for s in plan["sections"])


def test_tables_show_the_calculator_numbers(client, cafe):
    plan = client.get(f"/api/businesses/{cafe}/plan").json()

    summary = cells(section(plan, "summary"))
    assert "200 000 000 so'm" in summary  # loan
    assert "7 846 571 so'm" in summary  # monthly payment
    assert "30 720 000 so'm" in summary  # expected profit
    assert "42,7" in summary  # break-even customers a day
    assert "42,9%" in summary  # own share
    assert "Chilonzor tumani, Toshkent shahri" in summary

    finance = cells(section(plan, "finance"))
    assert "-5 949 071 so'm" in finance  # bad scenario after the loan payment
    assert "Kredit to'lovi bilan: kuniga 52,2 mijoz" in finance

    taxes = cells(section(plan, "taxes"))
    assert "77 760 000 so'm" in taxes  # company, turnover tax
    assert "20 000 000 so'm" in taxes  # sole trader, turnover tax
    assert any("1 000 000 000 so'm" in c and "5 280 000 000 so'm" in c for c in taxes)

    loan = cells(section(plan, "loan"))
    assert "282 476 529 so'm" in loan  # total repaid
    assert "82 476 529 so'm" in loan  # of which interest: the two differ by exactly the loan
    assert any("bank e'lon qilmagan: faoliyat muddati talabi" in c for c in loan)
    assert any(c.startswith("mos kelmaydi") for c in loan)
    assert any(c.startswith("mos kel") and not c.startswith("mos kelmaydi") for c in loan)

    risks = cells(section(plan, "risks"))
    assert any("1 897 500 so'm" in c and "7 846 571 so'm" in c for c in risks)


def test_russian_plan_uses_russian_wording(client, cafe):
    plan = client.get(f"/api/businesses/{cafe}/plan", params={"lang": "ru"}).json()
    assert section(plan, "taxes")["title"] == "Налоги"
    assert "7 846 571 сум" in cells(section(plan, "summary"))


def test_every_number_in_the_tables_passes_the_checker(client, cafe):
    """The plan's own tables are the reference: nothing in them may be rejected."""
    with db.session() as session:
        business = session.get(db.Business, cafe)
        for lang in ("uz", "ru"):
            allowed = plans.allowed_for(session, business, lang)
            plan = plans.plan_view(session, business, lang)
            for sec in plan["sections"]:
                result = check_text("\n".join(cells(sec)), allowed)
                assert result.ok, (lang, sec["id"], result.problems)


GOOD_TEXT = (
    "Kafe Chilonzorda ochiladi. Kredit summasi 200 mln so'm, yillik 24%, muddati 36 oy. "
    "Oylik to'lov 7,85 mln so'm. Kutilgan holatda oylik foyda 30,72 mln so'm, "
    "zararsizlik nuqtasi kuniga 42,7 mijoz."
)
BAD_TEXT = "Oylik to'lov 8,34 mln so'm bo'ladi, foyda esa 95 mln so'm."


def put_text(client, business_id, section_id, markdown):
    return client.put(
        f"/api/businesses/{business_id}/plan/sections/{section_id}/narrative",
        json={"markdown": markdown},
    )


def test_text_with_correct_numbers_is_saved(client, cafe):
    response = put_text(client, cafe, "summary", GOOD_TEXT)
    assert response.status_code == 200
    assert response.json()["checked"] == 6
    narrative = section(client.get(f"/api/businesses/{cafe}/plan").json(), "summary")["narrative"]
    assert narrative == {
        "markdown": GOOD_TEXT,
        "author": "owner",
        "input_version": 1,
        "stale": False,
    }


def test_text_with_invented_numbers_is_rejected(client, cafe):
    response = put_text(client, cafe, "summary", BAD_TEXT)
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "numbers_not_from_calculations"
    assert [p["raw"] for p in detail["problems"]] == ["8,34 mln", "95 mln"]
    assert (
        section(client.get(f"/api/businesses/{cafe}/plan").json(), "summary")["narrative"] is None
    )


def test_text_goes_stale_when_the_numbers_change(client, cafe):
    put_text(client, cafe, "summary", GOOD_TEXT)
    client.patch(
        f"/api/businesses/{cafe}/inputs", json={"assumptions": {"monthly_rent": 15_000_000}}
    )
    plan = client.get(f"/api/businesses/{cafe}/plan").json()
    assert section(plan, "summary")["narrative"]["stale"] is True
    # The old profit figure no longer comes from the calculators.
    assert put_text(client, cafe, "summary", GOOD_TEXT).status_code == 422


def test_a_recorded_fact_may_be_quoted(client, cafe):
    text = "Chilonzor tumanida 260,3 ming aholi yashaydi."
    assert put_text(client, cafe, "market", text).status_code == 422
    with db.session() as session:
        plans.record_fact(
            session,
            session.get(db.Business, cafe),
            label="Chilonzor tumani aholisi",
            value=260_300,
            unit="kishi",
            source_url="https://siat.stat.uz/reports-filed/246/table-data",
            source_title="stat.uz",
        )
        with pytest.raises(ValueError):
            plans.record_fact(
                session,
                session.get(db.Business, cafe),
                label="x",
                value=1,
                unit=None,
                source_url="javascript:alert(1)",
            )
    assert put_text(client, cafe, "market", text).status_code == 200
    plan = client.get(f"/api/businesses/{cafe}/plan").json()
    assert plan["facts"][0]["source_title"] == "stat.uz"


def test_unknown_section_and_business(client, cafe):
    assert put_text(client, cafe, "nope", "matn").status_code == 404
    assert client.get("/api/businesses/nope/plan").status_code == 404


def test_html_shows_tables_and_escapes_text(client, cafe):
    put_text(client, cafe, "business", "Kafe **oilaviy** bo'ladi. <script>alert(1)</script>")
    html = client.get(f"/api/businesses/{cafe}/plan.html").text
    assert "<strong>oilaviy</strong>" in html
    assert "<script>" not in html
    # Uzbek apostrophes are set as typographic marks in the printed document, as on the web.
    assert f"7{NBSP}846{NBSP}571{NBSP}so‘m" in html
    assert html.count("<section") == 12


def test_document_has_cover_charts_and_page_numbers(client, cafe):
    with db.session() as session:
        business = session.get(db.Business, cafe)
        uz = render_html(plans.plan_view(session, business, "uz"))
        ru = render_html(plans.plan_view(session, business, "ru"))
    for html in (uz, ru):
        assert 'class="cover"' in html
        assert html.count('class="chart"') == 2  # profit by scenario, loan balance by year
        assert 'counter(page) " / " counter(pages)' in html
        assert "@font-face" in html and "<script" not in html
    # The cover figures are the calculator's: 350 mln project, 200 mln loan.
    assert ">350<" in uz and ">200<" in uz and ">350<" in ru
    # Each bank product carries a marker for how it fits.
    assert "st-fail" in uz or "st-maybe" in uz or "st-ok" in uz


def test_label_value_lines_become_a_ruled_list():
    blocks = [
        {"type": "text", "text": "Zararsizlik nuqtasi: kuniga 42,7 mijoz"},
        {"type": "text", "text": "Kredit bilan: kuniga 52,2 mijoz."},
        {"type": "text", "text": "Bu oddiy jumla, unda ikki nuqta yo'q."},
    ]
    grouped = _grouped(blocks)
    assert grouped[0]["type"] == "kv"
    assert grouped[0]["items"] == [
        ["Zararsizlik nuqtasi", "kuniga 42,7 mijoz"],
        ["Kredit bilan", "kuniga 52,2 mijoz"],
    ]
    assert grouped[1]["type"] == "text"


def test_uzbek_apostrophes_and_compact_money():
    assert tidy("so'm, o'z, bo'lim, ma'lumot") == "so‘m, o‘z, bo‘lim, ma’lumot"
    assert compact(22_873_429, "uz")[0] == "22,9"
    assert compact(22_873_429, "ru")[1].startswith("млн")
    assert compact(-5_949_071, "ru")[0].startswith("−")


def test_pdf_is_produced(client, cafe):
    with db.session() as session:
        plan = plans.plan_view(session, session.get(db.Business, cafe))
    try:
        pdf = render_pdf(render_html(plan))
    except PdfUnavailable as error:
        pytest.skip(f"no browser to print with: {error}")
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 20_000

    response = client.get(f"/api/businesses/{cafe}/plan.pdf")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
