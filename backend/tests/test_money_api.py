"""The money API end to end. The analysis side (`app.money` view, ingest, personas and the
deposit calculator) is stood in for, so these tests are about permission and action only."""

import sys
import time
from datetime import date
from types import SimpleNamespace

import money_support as support
import pytest
from fastapi.testclient import TestClient
from money_support import CARD

from app import db as database
from app.db import AgentRun, Business, InputSet
from app.main import create_app
from app.money.models import ActionLog, BankAccount, Offer, Proposal, Txn
from app.proposals import service as proposals

OVERVIEW_KEYS = {"profile", "summary", "recurring", "idle", "debt", "score", "health", "tax"}


def seed(db, business, persona):
    """What `app.money.personas.seed` promises: a ledger, a profile and a card."""
    db.add(InputSet(business_id=business.id, version=1, source="owner", data={"name": persona}))
    db.add(
        BankAccount(
            business_id=business.id,
            kind="card",
            name="Main card",
            bank="Practice bank",
            balance=CARD,
            opened_on=date(2026, 9, 1),
        )
    )
    for month in (9, 10, 11):
        db.add(
            Txn(
                business_id=business.id,
                date=date(2026, month, 10),
                amount=4_500_000,
                direction="in",
                counterparty="Aziz T.",
                note="ijara",
                category="rent_income",
                tax_class="rent",
                needs_review=True,
                confidence=0.6,
            )
        )
    db.add(
        Offer(
            business_id=business.id,
            kind="deposit",
            bank="Hamkorbank",
            name="Flexible",
            rate=21.0,
            term_months=12,
            min_amount=500_000,
            flexible=True,
        )
    )


def overview(db, business, lang):
    return {
        "id": business.id,
        "profile": {"name": "Sardor"},
        "summary": {"income_monthly": 19_000_000, "lang": lang},
        "recurring": [],
        "idle": {"idle": 4_000_000},
        "debt": {},
        "score": {},
        "health": {},
        "tax": {},
        "obligations": [],
    }


def transactions(db, business_id, limit, offset, category, q):
    return {"total": 0, "rows": [], "asked": [business_id, limit, offset, category, q]}


def project(amount, rate, months, capitalised):
    interest = amount * int(rate) // 100
    return {
        "monthly_interest": interest // 12,
        "total_interest": interest,
        "final": amount + interest,
    }


@pytest.fixture
def engine(monkeypatch):
    """The other half of the product, as small stand-ins."""
    stored = []

    def parse_statement(filename, content):
        if b"date" not in content:
            raise ValueError("this file is not a statement we can read")
        return [{"filename": filename, "size": len(content)}]

    def store(db, business, rows, source):
        stored.append((business.id, rows, source))
        return {"added": 12, "skipped": 1, "from": "2026-09-01", "to": "2026-11-20"}

    fakes = {
        "app.money.personas": SimpleNamespace(seed=seed),
        "app.money.view": SimpleNamespace(overview=overview, transactions=transactions),
        "app.money.ingest": SimpleNamespace(
            parse_statement=parse_statement, store=store, sort_unknown=lambda db, b, lang: 0
        ),
        "app.money.calc.deposit": SimpleNamespace(project=project),
    }
    for name, module in fakes.items():
        monkeypatch.setitem(sys.modules, name, module)
    return SimpleNamespace(stored=stored)


@pytest.fixture
def client(monkeypatch, tmp_path, engine):
    support.settings(monkeypatch, tmp_path)
    database.init_engine("sqlite://")
    with TestClient(create_app()) as c:
        yield c
    support.get_settings.cache_clear()


@pytest.fixture
def sardor(client):
    response = client.post("/api/workspaces", json={"language": "en", "persona": "sardor"})
    assert response.status_code == 201
    return response.json()["id"]


def workspace(client, workspace_id, **params):
    response = client.get(f"/api/workspaces/{workspace_id}", params=params)
    assert response.status_code == 200
    return response.json()


def balances(client, workspace_id) -> dict:
    accounts = workspace(client, workspace_id)["accounts"]
    return {a["kind"]: a["balance"] for a in accounts if a["status"] == "open"}


def propose_deposit(workspace_id, amount=4_000_000) -> int:
    with database.session() as db:
        business = db.get(Business, workspace_id)
        offer = db.query(Offer).filter_by(business_id=workspace_id, kind="deposit").one()
        action = {"type": "open_deposit", "params": {"offer_id": offer.id, "amount": amount}}
        return support.propose(db, business, action).id


def propose(workspace_id, action, kind) -> int:
    with database.session() as db:
        return support.propose(db, db.get(Business, workspace_id), action, kind=kind).id


def approve(client, workspace_id, proposal_id, **body):
    return client.post(
        f"/api/workspaces/{workspace_id}/proposals/{proposal_id}/approve", json=body or None
    )


# ---------------------------------------------------------------- workspace


def test_a_persona_workspace_shows_the_analysis_and_the_action_side_together(client, sardor):
    with database.session() as db:
        business = db.get(Business, sardor)
        assert (business.kind, business.business_type, business.language) == (
            "personal",
            "personal",
            "en",
        )
        db.add(AgentRun(business_id=sardor, kind="review", mode="example", language="en"))
        db.commit()

    view = workspace(client, sardor, lang="ru")
    assert OVERVIEW_KEYS <= set(view)
    assert {"accounts", "offers", "proposals", "actions", "mandate", "run"} <= set(view)
    assert (view["id"], view["kind"], view["language"]) == (sardor, "personal", "en")
    assert view["summary"]["lang"] == "ru"  # the asked language reaches the analysis
    assert [(a["kind"], a["balance"]) for a in view["accounts"]] == [("card", CARD)]
    assert [(o["bank"], o["rate"], o["kind"]) for o in view["offers"]] == [
        ("Hamkorbank", 21.0, "deposit")
    ]
    assert view["proposals"] == [] and view["actions"] == []
    assert view["bank"] == {"rules": [], "cancelled": []}
    tiers = {rule["action_type"]: rule["tier"] for rule in view["mandate"]}
    assert len(tiers) == 11 and tiers["loan_application"] == "never"
    assert (view["run"]["kind"], view["run"]["status"]) == ("review", "running")


def test_a_workspace_without_a_review_has_no_run(client, sardor):
    assert workspace(client, sardor)["run"] is None


def test_a_plain_workspace_keeps_its_profile(client):
    profile = {"name": "Shirin Uy", "activity": "confectionery", "regime": "yatt", "staff": 2}
    created = client.post(
        "/api/workspaces", json={"kind": "business", "language": "ru", "profile": profile}
    )
    assert created.status_code == 201
    with database.session() as db:
        business = db.get(Business, created.json()["id"])
        assert (business.kind, business.business_type, business.language) == (
            "business",
            "confectionery",
            "ru",
        )
        assert db.query(InputSet).filter_by(business_id=business.id).one().data == profile
    personal = client.post("/api/workspaces", json={"kind": "personal"}).json()["id"]
    with database.session() as db:
        assert db.get(Business, personal).business_type == "personal"


@pytest.mark.parametrize(
    "body", [{}, {"kind": "startup"}, {"persona": "bobur"}, {"kind": "personal", "language": "de"}]
)
def test_a_workspace_needs_a_kind_we_know(client, body):
    assert client.post("/api/workspaces", json=body).status_code == 422


def test_while_a_part_of_the_engine_is_missing_the_answer_is_not_ready(client, sardor, monkeypatch):
    monkeypatch.setitem(sys.modules, "app.money.personas", None)
    monkeypatch.setitem(sys.modules, "app.money.view", None)
    with database.session() as db:
        before = db.query(Business).count()
    refused = client.post("/api/workspaces", json={"persona": "shirin"})
    assert refused.status_code == 503 and "not ready" in refused.json()["detail"]
    with database.session() as db:
        assert db.query(Business).count() == before  # nothing half made
    assert client.get(f"/api/workspaces/{sardor}").status_code == 503
    assert client.get(f"/api/workspaces/{sardor}/transactions").status_code == 503
    # The action side does not need them.
    assert approve(client, sardor, propose_deposit(sardor)).status_code == 200


def test_only_money_workspaces_are_served(client):
    with database.session() as db:
        startup = Business(kind="startup", business_type="cafe")
        db.add(startup)
        db.commit()
        startup_id = startup.id
    for workspace_id in (startup_id, "nobody"):
        assert client.get(f"/api/workspaces/{workspace_id}").status_code == 404
        assert approve(client, workspace_id, 1).status_code == 404
        assert (
            client.put(f"/api/workspaces/{workspace_id}/mandate", json={"rules": []}).status_code
            == 404
        )


# ---------------------------------------------------------------- approve, decline, undo


def test_approving_a_deposit_moves_the_money_and_undo_brings_it_back(client, sardor):
    proposal_id = propose_deposit(sardor)
    response = approve(client, sardor, proposal_id)
    assert response.status_code == 200
    action = response.json()["action"]
    assert (action["status"], action["type"], action["proposal_id"]) == (
        "done",
        "open_deposit",
        proposal_id,
    )
    assert action["decided_by"] == "user" and action["can_undo"] is True
    assert action["receipt"]["reference"].startswith("CX-")
    assert response.json()["proposal"]["status"] == "done"
    assert balances(client, sardor) == {"card": CARD - 4_000_000, "deposit": 4_000_000}

    view = workspace(client, sardor)
    assert [a["id"] for a in view["actions"]] == [action["id"]]
    assert view["actions"][0]["can_undo"] is True and view["actions"][0]["undo_until"]
    assert view["proposals"][0]["status"] == "done"
    with database.session() as db:
        snapshot = db.get(ActionLog, action["id"]).approved_snapshot
        assert snapshot["title"] == "Put idle money to work"
        assert snapshot["action"]["params"]["amount"] == 4_000_000
        assert snapshot["impact_yearly"] == 840_000 and set(snapshot["steps"]) == set(
            proposals.STEP_KEYS
        )

    undone = client.post(f"/api/workspaces/{sardor}/actions/{action['id']}/undo")
    assert undone.status_code == 200
    assert undone.json()["action"]["status"] == "undone"
    assert [a["balance"] for a in undone.json()["accounts"]] == [CARD]
    assert balances(client, sardor) == {"card": CARD}
    assert workspace(client, sardor)["proposals"][0]["status"] == "undone"
    again = client.post(
        f"/api/workspaces/{sardor}/actions/{action['id']}/undo", params={"lang": "ru"}
    )
    assert again.status_code == 409 and "уже отменено" in again.json()["detail"]
    assert client.post(f"/api/workspaces/{sardor}/actions/999/undo").status_code == 404


def test_an_action_is_worded_in_every_language_and_done_once(client, sardor):
    """The screen changes language without anything being made again: the receipt, the title
    and the steps exist in each language, and trying the words out moved no money."""
    proposal_id = propose_deposit(sardor)
    action = approve(client, sardor, proposal_id).json()["action"]
    assert balances(client, sardor) == {"card": CARD - 4_000_000, "deposit": 4_000_000}
    with database.session() as db:
        assert db.query(Txn).filter_by(business_id=sardor, source="bank").count() == len(
            db.get(ActionLog, action["id"]).undo["params"]["txn_ids"]
        )
    assert set(action["words"]) == {"uz", "ru", "en"}
    (own,) = [lang for lang, said in action["words"].items() if said["title"] == action["title"]]
    for said in action["words"].values():
        assert said["title"] and len(said["steps"]) == len(action["steps"])
        assert said["receipt"]["reference"] == action["receipt"]["reference"]
        assert len(said["receipt"]["lines"]) == len(action["receipt"]["lines"])

    shown = {
        lang: workspace(client, sardor, lang=lang)["actions"][0] for lang in ("uz", "ru", "en")
    }
    assert shown[own]["title"] == action["title"]
    assert shown[own]["receipt"]["lines"] == action["receipt"]["lines"]
    assert len({shown[lang]["title"] for lang in shown}) == 3
    for lang, said in action["words"].items():
        assert shown[lang]["title"] == said["title"]
        assert shown[lang]["receipt"]["lines"] == said["receipt"]["lines"]
        assert [s["text"] for s in shown[lang]["steps"]] == said["steps"]
        assert all(s["at"] for s in shown[lang]["steps"])


def test_a_proposal_reads_in_the_language_of_the_screen(client, sardor):
    with database.session() as db:
        business = db.get(Business, sardor)
        offer = db.query(Offer).filter_by(business_id=sardor, kind="deposit").one()
        made = proposals.create(
            db,
            business,
            kind="idle_deposit",
            lang="uz",
            title="Pulni omonatga qo'yish",
            steps={"analysis": "a", "understanding": "b", "decision": "c", "action": "d"},
            risks=["xavf"],
            evidence={"figures": [{"label": "Bo'sh pul", "value": 1, "unit": "som"}]},
            action={"type": "open_deposit", "params": {"offer_id": offer.id, "amount": 1_000_000}},
            words={
                "ru": {
                    "title": "Положить деньги на вклад",
                    "steps": {
                        "analysis": "а",
                        "understanding": "б",
                        "decision": "в",
                        "action": "г",
                    },
                    "risks": ["риск"],
                    "figures": ["Свободные деньги"],
                },
            },
        )
        db.commit()
        pid = made.id
    by_lang = {
        lang: next(p for p in workspace(client, sardor, lang=lang)["proposals"] if p["id"] == pid)
        for lang in ("uz", "ru", "en")
    }
    assert by_lang["uz"]["title"] == "Pulni omonatga qo'yish"
    assert by_lang["ru"]["title"] == "Положить деньги на вклад"
    assert by_lang["ru"]["language"] == "ru" and by_lang["ru"]["risks"] == ["риск"]
    assert by_lang["ru"]["evidence"]["figures"][0]["label"] == "Свободные деньги"
    # A language it was not written in reads as it was written, never as nothing.
    assert by_lang["en"]["title"] == "Pulni omonatga qo'yish" and by_lang["en"]["language"] == "uz"


def test_approving_another_amount_recalculates_the_interest(client, sardor):
    proposal_id = propose_deposit(sardor)
    response = approve(client, sardor, proposal_id, amount=2_000_000)
    assert response.status_code == 200
    proposal = response.json()["proposal"]
    assert proposal["action"]["params"]["amount"] == 2_000_000
    assert (proposal["impact_monthly"], proposal["impact_yearly"]) == (35_000, 420_000)
    assert balances(client, sardor) == {"card": CARD - 2_000_000, "deposit": 2_000_000}
    with database.session() as db:
        snapshot = db.get(ActionLog, response.json()["action"]["id"]).approved_snapshot
        assert snapshot["action"]["params"]["amount"] == 2_000_000
        assert snapshot["impact_yearly"] == 420_000


def test_an_amount_that_makes_no_sense_is_refused_before_anything_happens(client, sardor):
    proposal_id = propose_deposit(sardor)
    assert approve(client, sardor, proposal_id, amount=0).status_code == 422
    stop = propose(
        sardor, {"type": "cancel_subscription", "params": {"recurring_key": "netflix"}}, "sub"
    )
    assert approve(client, sardor, stop, amount=5).status_code == 422
    view = workspace(client, sardor)
    assert [p["status"] for p in view["proposals"]] == ["proposed", "proposed"]
    assert view["actions"] == [] and balances(client, sardor) == {"card": CARD}


def test_what_the_mandate_forbids_cannot_be_approved(client, sardor):
    proposal_id = propose_deposit(sardor)
    never = {"rules": [{"action_type": "open_deposit", "tier": "never", "limit": 0}]}
    changed = client.put(f"/api/workspaces/{sardor}/mandate", json=never)
    assert changed.status_code == 200
    assert changed.json()["proposals"][0]["tier"] == "never"

    refused = approve(client, sardor, proposal_id)
    assert refused.status_code == 409 and "mandate" in refused.json()["detail"]
    view = workspace(client, sardor)
    assert view["proposals"][0]["status"] == "proposed" and view["actions"] == []
    assert balances(client, sardor) == {"card": CARD}

    ask = {"rules": [{"action_type": "open_deposit", "tier": "ask", "limit": 0}]}
    assert client.put(f"/api/workspaces/{sardor}/mandate", json=ask).status_code == 200
    assert approve(client, sardor, proposal_id).status_code == 200
    assert balances(client, sardor)["card"] == CARD - 4_000_000


def test_a_proposal_is_decided_once(client, sardor):
    first = propose_deposit(sardor)
    assert approve(client, sardor, first).status_code == 200
    assert approve(client, sardor, first).status_code == 409
    assert balances(client, sardor)["card"] == CARD - 4_000_000

    second = propose(sardor, {"type": "open_pot", "params": {"name": "Trip", "purpose": ""}}, "pot")
    declined = client.post(f"/api/workspaces/{sardor}/proposals/{second}/decline")
    assert declined.status_code == 200 and declined.json()["proposal"]["status"] == "declined"
    assert client.post(f"/api/workspaces/{sardor}/proposals/{second}/decline").status_code == 409
    assert approve(client, sardor, second).status_code == 409
    assert client.post(f"/api/workspaces/{sardor}/proposals/999/decline").status_code == 404
    assert approve(client, sardor, 999).status_code == 404


def test_not_enough_money_comes_back_as_a_failed_action(client, sardor):
    response = approve(client, sardor, propose_deposit(sardor, CARD + 1))
    assert response.status_code == 200
    action = response.json()["action"]
    assert action["status"] == "failed" and action["can_undo"] is False
    assert "Not enough money" in action["receipt"]["error"]
    assert response.json()["proposal"]["status"] == "failed"
    assert balances(client, sardor) == {"card": CARD}


def test_in_the_background_the_answer_comes_at_once_and_the_action_finishes(
    monkeypatch, tmp_path, engine
):
    support.settings(monkeypatch, tmp_path)
    monkeypatch.setenv("APP_RUN_IN_BACKGROUND", "true")
    support.get_settings.cache_clear()
    database.init_engine(f"sqlite:///{(tmp_path / 'bank.sqlite').as_posix()}")
    with TestClient(create_app()) as client:
        sardor = client.post("/api/workspaces", json={"persona": "sardor"}).json()["id"]
        response = approve(client, sardor, propose_deposit(sardor))
        assert response.status_code == 200
        assert response.json()["action"]["status"] in ("running", "done")
        for _ in range(100):
            view = workspace(client, sardor)
            if view["actions"][0]["status"] != "running":
                break
            time.sleep(0.05)
        assert view["actions"][0]["status"] == "done"
        assert view["proposals"][0]["status"] == "done"
        assert balances(client, sardor) == {"card": CARD - 4_000_000, "deposit": 4_000_000}
    support.get_settings.cache_clear()


# ---------------------------------------------------------------- mandate


def test_the_mandate_can_be_changed_rule_by_rule(client, sardor):
    body = {"rules": [{"action_type": "open_deposit", "tier": "auto", "limit": 5_000_000}]}
    response = client.put(f"/api/workspaces/{sardor}/mandate", json=body)
    assert response.status_code == 200
    rules = {r["action_type"]: (r["tier"], r["limit"]) for r in response.json()["mandate"]}
    assert rules["open_deposit"] == ("auto", 5_000_000)
    assert rules["set_setaside"] == ("auto", 1_000_000)
    assert workspace(client, sardor)["mandate"] == response.json()["mandate"]

    for rule in (
        {"action_type": "launch_rocket", "tier": "ask", "limit": 0},
        {"action_type": "transfer", "tier": "sometimes", "limit": 0},
        {"action_type": "transfer", "tier": "auto", "limit": -1},
    ):
        bad = client.put(f"/api/workspaces/{sardor}/mandate", json={"rules": [rule]})
        assert bad.status_code == 422


# ---------------------------------------------------------------- ledger


def test_a_statement_goes_through_the_ingest_and_a_card_appears(client, engine):
    plain = client.post("/api/workspaces", json={"kind": "personal"}).json()["id"]
    upload = client.post(
        f"/api/workspaces/{plain}/statement",
        files={"file": ("statement.csv", b"date,amount\n2026-11-01,5", "text/csv")},
    )
    assert upload.status_code == 200
    assert upload.json() == {
        "added": 12,
        "skipped": 1,
        "from": "2026-09-01",
        "to": "2026-11-20",
        "sorted_by_model": 0,
    }
    assert engine.stored == [(plain, [{"filename": "statement.csv", "size": 24}], "statement")]
    assert [a["kind"] for a in workspace(client, plain)["accounts"]] == ["card"]

    unreadable = client.post(
        f"/api/workspaces/{plain}/statement", files={"file": ("x.csv", b"hello", "text/csv")}
    )
    assert unreadable.status_code == 422 and "not a statement" in unreadable.json()["detail"]
    empty = client.post(
        f"/api/workspaces/{plain}/statement", files={"file": ("x.csv", b"", "text/csv")}
    )
    assert empty.status_code == 400


def test_transactions_are_asked_of_the_engine_with_the_filters(client, sardor):
    listed = client.get(
        f"/api/workspaces/{sardor}/transactions",
        params={"limit": 20, "offset": 40, "category": "groceries", "q": "korzinka"},
    )
    assert listed.json()["asked"] == [sardor, 20, 40, "groceries", "korzinka"]
    assert client.get(f"/api/workspaces/{sardor}/transactions").json()["asked"] == [
        sardor,
        50,
        0,
        None,
        None,
    ]


def test_the_user_can_say_what_a_ledger_row_is(client, sardor):
    with database.session() as db:
        txn_id = db.query(Txn).filter_by(business_id=sardor).first().id
    patched = client.patch(
        f"/api/workspaces/{sardor}/transactions/{txn_id}",
        json={"category": "salary", "lane": "business"},
    )
    assert patched.status_code == 200
    txn = patched.json()["txn"]
    assert (txn["category"], txn["lane"], txn["tax_class"]) == ("salary", "business", "salary")
    assert (txn["needs_review"], txn["confidence"]) == (False, 1.0)

    url = f"/api/workspaces/{sardor}/transactions"
    assert client.patch(f"{url}/{txn_id}", json={"category": "yachts"}).status_code == 422
    assert client.patch(f"{url}/{txn_id}", json={"lane": "pirate"}).status_code == 422
    assert client.patch(f"{url}/99999", json={"lane": "personal"}).status_code == 404
    other = client.post("/api/workspaces", json={"kind": "personal"}).json()["id"]
    foreign = client.patch(
        f"/api/workspaces/{other}/transactions/{txn_id}", json={"lane": "personal"}
    )
    assert foreign.status_code == 404


# ---------------------------------------------------------------- files


def test_the_declaration_pack_can_be_downloaded(client, sardor):
    proposal_id = propose(
        sardor, {"type": "prepare_declaration", "params": {"year": 2026, "kind": "rent"}}, "rent"
    )
    action = approve(client, sardor, proposal_id).json()["action"]
    assert action["status"] == "done" and action["can_undo"] is False
    download = action["receipt"]["download"]

    file = client.get(download["path"])
    assert file.status_code == 200
    assert file.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert download["name"] in file.headers["content-disposition"]
    assert file.content[:2] == b"PK"

    assert client.get(f"/api/workspaces/{sardor}/packs/missing.xlsx").status_code == 404
    assert client.get(f"/api/workspaces/{sardor}/packs/..%2F..%2Fapp.sqlite").status_code == 404
    other = client.post("/api/workspaces", json={"kind": "personal"}).json()["id"]
    assert client.get(f"/api/workspaces/{other}/packs/{download['name']}").status_code == 404
    undo = client.post(f"/api/workspaces/{sardor}/actions/{action['id']}/undo")
    assert undo.status_code == 409 and "draft" in undo.json()["detail"]


def test_nothing_is_left_executing(client, sardor):
    for amount in (1_000_000, CARD * 2, 100):
        approve(client, sardor, propose_deposit(sardor, amount))
        with database.session() as db:
            assert db.query(Proposal).filter_by(status="executing").count() == 0
            assert db.query(ActionLog).filter_by(status="running").count() == 0
