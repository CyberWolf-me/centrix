"""The API end to end, on an in-memory database."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import db
from app.events import events_after
from app.main import create_app
from app.services import instant
from app.services.businesses import deep_merge
from app.services.instant import collect_numbers, default_inputs


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(instant, "today", lambda: date(2026, 11, 17))
    db.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c


# The worked example.
DILNOZA = {
    "business_type": "cafe",
    "description": "Chilonzorda kichik kafe ochmoqchiman",
    "legal_form": "mchj",
    "own_funds": 150_000_000,
    "loan_amount": 200_000_000,
    "collateral_value": 250_000_000,
    "overrides": {
        "assumptions": {
            "tax_regime": "turnover_tax",
            "avg_check": 45_000,
            "customers_per_day": {"bad": 45, "expected": 80, "good": 110},
            "cogs_share": 0.35,
            "monthly_payroll": 18_000_000,
            "employees": 4,
            "monthly_rent": 10_000_000,
            "monthly_other_costs": 5_000_000,
            "loan": {"annual_rate": 0.24},
        }
    },
}


def scenario(view, name):
    return next(s for s in view["results"]["model"]["scenarios"] if s["name"] == name)


def test_health_and_business_types(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    types = client.get("/api/meta/business-types").json()["types"]
    assert len(types) == 12
    assert {"key", "names", "activity"} <= set(types[0])


def test_create_business_matches_the_worked_example(client):
    response = client.post("/api/businesses", json=DILNOZA)
    assert response.status_code == 201
    view = response.json()

    assert view["inputs_version"] == 1
    model = view["results"]["model"]
    assert model["break_even_customers_per_day"] == 42.7
    assert model["break_even_with_loan_customers_per_day"] == 52.2
    assert scenario(view, "expected")["profit_before_loan"] == 30_720_000
    assert scenario(view, "expected")["loan_payment"] == 7_846_571
    assert scenario(view, "bad")["profit_after_loan"] == -5_949_071
    assert model["funding"] == {
        "startup_total": 350_000_000,
        "own_funds": 150_000_000,
        "loan_amount": 200_000_000,
        "gap": 0,
        "own_share": 0.429,
    }

    # Tax is shown for both legal forms.
    tax = view["results"]["tax"]
    assert tax["mchj"]["cheapest"] == "turnover_tax"
    totals = {form: {r["regime"]: r["total"] for r in tax[form]["regimes"]} for form in tax}
    assert totals["mchj"]["turnover_tax"] == 77_760_000
    assert totals["yatt"]["turnover_tax"] == 20_000_000

    # A new business fails products that need a track record.
    loans = {r["product_id"]: r for r in view["results"]["loans"]["results"]}
    assert not loans["hamkor_business_development"]["eligible"]
    assert loans["ipak_yoli_ilk_qadam"]["eligible"]


def test_defaults_when_the_owner_gives_only_a_type(client):
    view = client.post("/api/businesses", json={"business_type": "grocery"}).json()
    a = view["inputs"]["assumptions"]
    assert a["activity"] == "trade"
    assert a["avg_check"] == 25_000
    assert a["cogs_share"] == 0.8
    assert a["monthly_payroll"] + a["monthly_rent"] + a["monthly_other_costs"] == 15_000_000
    assert a["loan"] is None
    # No money said: the start costs the typical figure, all of it missing. No loan is
    # planned, but the banks that would lend the missing part are listed.
    assert view["results"]["needed"]["gap"] == a["startup_costs"][0]["amount"] > 0
    assert view["results"]["loans"]["for_gap"] is True
    assert view["results"]["model"]["loan_schedule"] is None
    assert view["results"]["benchmark"]["confidence"] == "low"


def test_get_returns_the_same_view(client):
    created = client.post("/api/businesses", json=DILNOZA).json()
    fetched = client.get(f"/api/businesses/{created['business']['id']}").json()
    assert fetched == created


def test_changing_an_input_recalculates_everything(client):
    business_id = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
    response = client.patch(
        f"/api/businesses/{business_id}/inputs",
        json={"assumptions": {"monthly_rent": 15_000_000}},
    )
    assert response.status_code == 200
    view = response.json()
    assert view["inputs_version"] == 2
    assert view["inputs_source"] == "owner"
    # 5 mln more rent, 5 mln less profit; other inputs untouched.
    assert scenario(view, "expected")["profit_before_loan"] == 25_720_000
    assert view["inputs"]["assumptions"]["avg_check"] == 45_000
    assert view["results"]["model"]["break_even_customers_per_day"] > 42.7


def test_removing_the_loan(client):
    business_id = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
    view = client.patch(
        f"/api/businesses/{business_id}/inputs", json={"assumptions": {"loan": None}}
    ).json()
    assert scenario(view, "expected")["loan_payment"] == 0
    assert view["results"]["model"]["funding"]["gap"] == 200_000_000
    # The banks are now listed for the missing 200 mln, as options.
    assert view["results"]["loans"]["for_gap"] is True
    assert view["results"]["loans"]["gap"] == 200_000_000


def test_bad_input_is_rejected_and_nothing_changes(client):
    business_id = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
    response = client.patch(
        f"/api/businesses/{business_id}/inputs", json={"assumptions": {"cogs_share": 1.5}}
    )
    assert response.status_code == 422
    assert client.get(f"/api/businesses/{business_id}").json()["inputs_version"] == 1


def test_unknown_things_give_clear_errors(client):
    assert client.post("/api/businesses", json={"business_type": "spaceport"}).status_code == 422
    assert client.get("/api/businesses/nope").status_code == 404
    assert client.patch("/api/businesses/nope/inputs", json={}).status_code == 404


def test_events_are_recorded_in_order(client):
    business_id = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
    client.patch(f"/api/businesses/{business_id}/inputs", json={"assumptions": {"employees": 5}})
    with db.session() as session:
        events = events_after(session, business_id, 0)
        assert [e.type for e in events] == [
            "business.created",
            "results.updated",
            "results.updated",
        ]
        assert events[-1].payload == {"version": 2, "source": "owner"}
        assert events_after(session, business_id, events[1].id) == events[2:]


def test_default_legal_form_depends_on_staff():
    # One or two employees by default: a sole trader is allowed and cheaper.
    assert default_inputs("coffee_to_go").assumptions.legal_form == "yatt"
    # The owner's own choice always wins.
    assert default_inputs("coffee_to_go", legal_form="mchj").assumptions.legal_form == "mchj"


def test_helpers():
    assert deep_merge({"a": {"b": 1, "c": 2}, "d": 3}, {"a": {"b": 9}, "d": None}) == {
        "a": {"b": 9, "c": 2},
        "d": None,
    }
    assert collect_numbers({"a": 1, "b": [2.5, {"c": 3}], "d": True, "e": None, "f": "x"}) == {
        1.0,
        2.5,
        3.0,
    }


def test_delete_removes_the_business_and_everything_stored_for_it(client):
    business_id = client.post("/api/businesses", json=DILNOZA).json()["business"]["id"]
    assert client.delete(f"/api/businesses/{business_id}").status_code == 204
    assert client.get(f"/api/businesses/{business_id}").status_code == 404
    with db.session() as session:
        for table in (db.InputSet, db.ModelRun, db.Event):
            assert session.query(table).filter_by(business_id=business_id).count() == 0
    assert client.delete(f"/api/businesses/{business_id}").status_code == 404


def test_the_place_is_named_in_both_languages(client):
    body = {**DILNOZA, "district": "Chilonzor tumani", "region": "Toshkent shahri"}
    created = client.post("/api/businesses", json=body).json()["business"]
    assert created["place"]["uz"] == "Chilonzor tumani, Toshkent shahri"
    assert created["place"]["ru"] == "Чиланзарский район, город Ташкент"

    plan = client.get(f"/api/businesses/{created['id']}/plan?lang=ru").json()
    assert plan["place"] == "Чиланзарский район, город Ташкент"


def test_an_unknown_place_keeps_the_owners_words(client):
    body = {"business_type": "grocery", "district": "Qayerdadir", "region": "Uzoqda"}
    created = client.post("/api/businesses", json=body).json()["business"]
    words = "Qayerdadir, Uzoqda"
    assert created["place"] == {"uz": words, "ru": words, "en": words}
