"""Centrix v2: what the map draws (hexagons, anchors, shapes) and what the run screen is told."""

from __future__ import annotations

import gzip
import json
from types import SimpleNamespace

from app.agent import narrate
from app.market import places, site
from tests.test_site import LAT, LON, M_LAT, M_LON, client, geo_dir, new_cafe, write_geo  # noqa: F401


def _geo(tmp_path, anchors: bool = True):
    folder = write_geo(tmp_path / "geo")
    if anchors:
        rows = [
            [
                LAT + 120 * M_LAT,
                LON,
                "metro",
                "Chilonzor",
                None,
                "Чиланзар",
            ],
            [LAT, LON - 300 * M_LON, "school", "164-maktab", None, None],
            [LAT + 3000 * M_LAT, LON, "bazaar", "Far", None, None],
        ]
        with gzip.open(folder / "anchors.json.gz", "wt", encoding="utf-8") as fh:
            json.dump({"rows": rows}, fh)
    places._load.cache_clear()
    return places.load(folder)


def test_site_analysis_gives_the_map_hexagons_anchors_and_shapes(tmp_path):
    geo = _geo(tmp_path)
    result = site.analyse(geo, "cafe", LAT, LON, 500, "ru")

    categories = result["competitors"]["categories"]
    assert [c["shape"] for c in categories][:3] == ["circle", "square", "triangle"]
    for item in result["competitors"]["items"]:
        assert item["shape"] == site.shape_of(item["category"], [c["key"] for c in categories])

    anchors = result["anchors"]
    assert anchors["count"] == 2  # the far bazaar is outside the circle
    assert anchors["items"][0]["kind"] == "metro" and anchors["items"][0]["letter"] == "M"
    assert anchors["items"][0]["name"] == "Чиланзар" and anchors["items"][0]["distance_m"] == 120
    assert {k["key"] for k in anchors["kinds"]} == {"metro", "school"}

    hexes = result["hexes"]
    assert hexes["size_m"] == site.HEX_SIZE_M and hexes["radius_m"] == site.HEX_MIN_RADIUS_M
    cells = hexes["cells"]
    assert len(cells) > 100
    # Every person of the made-up grid within reach lands in exactly one hexagon.
    assert sum(c[2] for c in cells) == 700
    assert hexes["max"] == max(c[2] for c in cells)
    assert result["walk"] == {"metres_per_minute": 80, "minutes": [5, 10]}


def test_the_hexagon_grid_does_not_move_with_the_point(tmp_path):
    geo = _geo(tmp_path)
    a = {(c[0], c[1]) for c in site.hex_field(geo, LAT, LON, 500)["cells"]}
    b = {(c[0], c[1]) for c in site.hex_field(geo, LAT + 40 * M_LAT, LON, 500)["cells"]}
    assert len(a & b) > 0.8 * len(a)


def test_without_an_anchors_file_the_map_still_works(tmp_path):
    geo = _geo(tmp_path, anchors=False)
    result = site.analyse(geo, "cafe", LAT, LON, 500, "uz")
    assert result["anchors"]["count"] == 0 and result["hexes"]["cells"]


def test_around_with_detail_returns_what_the_map_draws(client, tmp_path, monkeypatch):  # noqa: F811
    _geo(tmp_path)
    monkeypatch.setenv("APP_GEO_DIR", str(tmp_path / "geo"))
    places._load.cache_clear()
    url = f"/api/meta/around?type=cafe&lat={LAT}&lon={LON}&lang=en"
    short = client.get(url).json()
    assert set(short) == {"available", "covered", "radius", "competitors"}
    full = client.get(url + "&detail=true").json()
    assert full["competitors"]["items"] and full["hexes"]["cells"] and full["anchors"]["items"]
    assert full["point"] == {"lat": LAT, "lon": LON}


class FakeLog:
    def __init__(self):
        self.lines: list[dict] = []

    def activity(self, kind, text, url=None, topic=None, **detail):
        self.lines.append({"kind": kind, "text": text, "url": url, **detail})


def test_passage_prefers_figures_and_the_words_of_the_search():
    menu = "Bosh sahifa Kirish Ro'yxatdan o'tish Kategoriyalar " * 10
    body = "Chilonzor tumanida kafe uchun joy ijarasi oyiga 12 500 000 so'm, 80 kv.m."
    tail = " Boshqa e'lonlar va havolalar." * 20
    text = narrate.passage(menu + body + tail, ["kafe ijarasi Chilonzor"])
    assert "12 500 000" in text and len(text) <= narrate.EXCERPT_CHARS + 2
    assert narrate.passage("Short page.", []) == "Short page."


def test_search_results_and_calculator_figures_are_copied_not_computed():
    log = FakeLog()
    result = {
        "results": [
            {
                "title": "Ijara",
                "url": "https://olx.uz/a",
                "domain": "olx.uz",
                "on_trusted_list": True,
            },
            {"title": "Ish", "url": "https://hh.uz/b", "domain": "hh.uz", "on_trusted_list": True},
        ]
    }
    narrate.search_done(log, "en", "kafe ijara", result)
    (line,) = log.lines
    assert line["phase"] == "results" and line["text"] == "2 results: olx.uz, hh.uz"
    assert [r["domain"] for r in line["results"]] == ["olx.uz", "hh.uz"]

    plan = {
        "headline": {"expected_monthly_sales": 86_400_000, "break_even_customers_per_day": 41.2}
    }
    figures = narrate.calc_figures("get_plan", plan)
    assert {"key": "sales", "value": 86_400_000, "unit": "uzs_month"} in figures
    assert {"key": "break_even", "value": 41.2, "unit": "per_day"} in figures
    tax = {"cheapest": "turnover_tax", "annual_sales": 1e9, "regimes": [
        {"regime": "general", "total": 9}, {"regime": "turnover_tax", "total": 4}]}  # fmt: skip
    assert narrate.calc_figures("compare_tax_regimes", tax)[0] == {
        "key": "tax_year",
        "value": 4,
        "unit": "uzs_year",
    }


def test_a_recorded_fact_shows_where_the_figure_stands():
    log = FakeLog()
    fact = SimpleNamespace(
        label="Ijara",
        value=12_500_000.0,
        unit="so'm",
        quote="Oylik ijara 12,5 mln so'm, kommunal alohida.",
        source_url="https://www.olx.uz/d/1",
        source_title="Ijara — olx.uz",
    )
    narrate.fact_recorded(log, "Noted", fact)
    payload = log.lines[0]["fact"]
    assert payload["figure"] == "12,5 mln" and payload["domain"] == "olx.uz"


def test_redact_hides_phones_and_emails_but_keeps_figures():
    from app.agent.narrate import redact

    assert "998" not in redact("Tel: +998 97 900 90 76, call now")
    assert "someone" not in redact("write to someone.x@gmail.com")
    assert redact("rent 12 500 000 so'm a month") == "rent 12 500 000 so'm a month"
    assert redact("wage 7 282 876 UZS") == "wage 7 282 876 UZS"


def test_snippet_drops_the_title_echo():
    from app.agent.narrate import snippet_text

    assert snippet_text("Title: Rent | OLX **Shop** for rent", "Rent | OLX") == "Shop for rent"


def test_site_facts_follow_the_plan_language_not_the_page(client, geo_dir):  # noqa: F811
    from app import db as database
    from app.agent.runs import relabel_site_facts
    from app.db import Business

    bid = new_cafe(client)
    with database.session() as db:
        business = db.get(Business, bid)
        business.language = "uz"
        db.commit()
    client.put(f"/api/businesses/{bid}/site/point?lang=en", json={"lat": LAT, "lon": LON})
    client.get(f"/api/businesses/{bid}/site?lang=ru")

    def labels():
        return sorted(f["label"] for f in client.get(f"/api/businesses/{bid}/plan").json()["facts"])

    first = labels()
    assert len(first) == 2 and all("Tanlangan nuqtadan" in label for label in first)
    with database.session() as db:
        relabel_site_facts(db, db.get(Business, bid), "en")
    second = labels()
    assert len(second) == 2 and all("chosen spot" in label for label in second)
    client.get(f"/api/businesses/{bid}/site?lang=uz")
    assert labels() == second
