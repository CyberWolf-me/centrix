"""Proposals: checked when made, shown once, and moved through their life with events."""

import sys
from datetime import date
from types import SimpleNamespace

import money_support as support
import pytest

from app.actions.base import ActionError
from app.mandate import service as mandate
from app.money.models import Proposal
from app.proposals import service as proposals


@pytest.fixture
def w(monkeypatch, tmp_path):
    for world in support.world(monkeypatch, tmp_path):
        world.offer = support.add_offer(world.db, world.business)
        yield world


def deposit(w, amount=4_000_000, offer=None):
    return {
        "type": "open_deposit",
        "params": {"offer_id": (offer or w.offer).id, "amount": amount, "from": "card"},
    }


def test_a_proposal_is_saved_with_its_tier_and_shown_to_the_browser(w):
    before = support.last_event_id(w.db, w.business.id)
    proposal = support.propose(w.db, w.business, deposit(w), run_id=7, lang="ru")

    assert (proposal.status, proposal.tier, proposal.lane) == ("proposed", "ask", "personal")
    assert (proposal.language, proposal.author, proposal.run_id) == ("ru", "rules", 7)
    assert proposal.action == deposit(w)
    view = proposals.view(proposal)
    assert view["amount_editable"] is True and view["decided_at"] is None
    assert set(view["steps"]) == {"analysis", "understanding", "decision", "action"}
    assert (view["impact_monthly"], view["impact_yearly"]) == (70_000, 840_000)
    assert support.events(w.db, w.business.id, before) == [("proposal.created", {"proposal": view})]
    assert proposals.list(w.db, w.business.id) == [view]


def test_the_tier_follows_the_mandate(w):
    setaside = {"type": "set_setaside", "params": {"percent": 1, "pot": "Tax", "monthly": 570_000}}
    assert support.propose(w.db, w.business, setaside, kind="tax_pot").tier == "auto"
    big = {"type": "set_setaside", "params": {"percent": 4, "pot": "Rent", "monthly": 2_300_000}}
    assert support.propose(w.db, w.business, big, kind="rent_pot").tier == "ask"
    loan = support.add_offer(w.db, w.business, kind="loan", rate=24.0)
    application = {
        "type": "loan_application",
        "params": {"offer_id": loan.id, "amount": 20_000_000, "months": 24},
    }
    assert support.propose(w.db, w.business, application, kind="loan").tier == "never"


@pytest.mark.parametrize(
    "action",
    [
        {"type": "launch_rocket", "params": {}},
        {"type": "open_deposit", "params": {"offer_id": 1, "amount": 0}},
        {"type": "open_deposit", "params": {"amount": 1_000_000}},
        {"type": "transfer", "params": {"from": "card", "amount": 5}},
        {"type": "set_setaside", "params": {"percent": 140, "pot": "Tax"}},
        {"type": "schedule_payment", "params": {"to": "Rent", "amount": 5, "date": "soon"}},
        {"params": {"amount": 5}},
    ],
)
def test_an_action_we_cannot_carry_out_is_refused(w, action):
    with pytest.raises(ActionError) as refused:
        support.propose(w.db, w.business, action)
    assert refused.value.status == 422
    assert w.db.query(Proposal).count() == 0


def test_the_same_proposal_again_replaces_the_card_instead_of_adding_one(w):
    first = support.propose(w.db, w.business, deposit(w), run_id=1)
    again = support.propose(w.db, w.business, deposit(w), run_id=1, title="Fresh wording")
    assert again.id == first.id
    assert w.db.query(Proposal).count() == 1
    assert proposals.list(w.db, w.business.id)[0]["title"] == "Fresh wording"


def test_a_new_review_refreshes_the_cards_of_the_one_before(w):
    old = support.propose(w.db, w.business, deposit(w, 4_000_000), run_id=1)
    better = support.add_offer(w.db, w.business, bank="Kapitalbank", rate=22.0)
    new = support.propose(
        w.db, w.business, deposit(w, 4_300_000, better), run_id=2, impact_yearly=946_000
    )
    assert new.id == old.id and w.db.query(Proposal).count() == 1
    assert new.action["params"] == {"offer_id": better.id, "amount": 4_300_000, "from": "card"}
    assert (new.run_id, new.impact_yearly) == (2, 946_000)


def test_different_things_stay_different_cards(w):
    other = support.add_offer(w.db, w.business, bank="Kapitalbank", rate=22.0)
    support.propose(w.db, w.business, deposit(w), run_id=1)
    support.propose(w.db, w.business, deposit(w, offer=other), run_id=1)  # an alternative
    for key in ("netflix", "spotify"):
        support.propose(
            w.db,
            w.business,
            {"type": "cancel_subscription", "params": {"recurring_key": key}},
            kind="subscription",
            run_id=1,
        )
    assert w.db.query(Proposal).count() == 4
    # The next run touches only its own counterpart.
    support.propose(
        w.db,
        w.business,
        {"type": "cancel_subscription", "params": {"recurring_key": "spotify"}},
        kind="subscription",
        run_id=2,
    )
    assert w.db.query(Proposal).count() == 4


def test_a_decided_proposal_is_left_alone(w):
    first = support.propose(w.db, w.business, deposit(w))
    proposals.decline(w.db, w.business, first.id)
    w.db.commit()
    second = support.propose(w.db, w.business, deposit(w))
    assert second.id != first.id
    assert [p["status"] for p in proposals.list(w.db, w.business.id)] == ["declined", "proposed"]


def test_declining_tells_the_browser_and_cannot_be_done_twice(w):
    proposal = support.propose(w.db, w.business, deposit(w))
    before = support.last_event_id(w.db, w.business.id)
    proposals.decline(w.db, w.business, proposal.id)
    w.db.commit()
    assert proposal.status == "declined" and proposal.decided_at is not None
    assert support.events(w.db, w.business.id, before) == [
        ("proposal.updated", {"id": proposal.id, "status": "declined"})
    ]
    with pytest.raises(ActionError) as twice:
        proposals.decline(w.db, w.business, proposal.id)
    assert twice.value.status == 409
    with pytest.raises(ActionError) as missing:
        proposals.decline(w.db, w.business, 999)
    assert missing.value.status == 404


def test_another_amount_is_checked_and_the_interest_worked_out_again(w, monkeypatch):
    asked = []

    def project(amount, rate, months, capitalised):
        asked.append((amount, rate, months, capitalised))
        return {"monthly_interest": 35_000, "total_interest": 420_000, "final": amount + 420_000}

    monkeypatch.setitem(sys.modules, "app.money.calc.deposit", SimpleNamespace(project=project))
    proposal = support.propose(w.db, w.business, deposit(w))

    proposals.edit_amount(w.db, w.business, proposal, 2_000_000)
    assert asked == [(2_000_000, 21.0, 12, False)]
    assert proposal.action["params"]["amount"] == 2_000_000
    assert (proposal.impact_monthly, proposal.impact_yearly) == (35_000, 420_000)

    with pytest.raises(ActionError):
        proposals.edit_amount(w.db, w.business, proposal, 0)
    stop = support.propose(
        w.db,
        w.business,
        {"type": "cancel_subscription", "params": {"recurring_key": "netflix"}},
        kind="subscription",
    )
    with pytest.raises(ActionError) as fixed:
        proposals.edit_amount(w.db, w.business, stop, 5)
    assert fixed.value.status == 422


def test_without_the_deposit_calculator_an_edit_says_not_ready(w, monkeypatch):
    monkeypatch.setitem(sys.modules, "app.money.calc.deposit", None)
    proposal = support.propose(w.db, w.business, deposit(w))
    with pytest.raises(proposals.NotReady):
        proposals.edit_amount(w.db, w.business, proposal, 2_000_000)
    w.db.rollback()
    assert proposal.action["params"]["amount"] == 4_000_000


def test_the_tier_is_looked_up_again_after_the_mandate_changes(w):
    proposal = support.propose(w.db, w.business, deposit(w))
    mandate.set_rules(
        w.db, w.business.id, [{"action_type": "open_deposit", "tier": "auto", "limit": 5_000_000}]
    )
    proposals.retier(w.db, w.business.id)
    w.db.commit()
    assert proposal.tier == "auto"


def test_a_declaration_proposal_carries_the_rows_it_is_about(w):
    rent = support.add_txn(
        w.db, w.business, date(2026, 10, 10), 4_500_000, "in", counterparty="Aziz T.", note="ijara"
    )
    proposal = support.propose(
        w.db,
        w.business,
        {"type": "prepare_declaration", "params": {"year": 2026, "kind": "rent"}},
        kind="rent_tax",
        evidence={"txn_ids": [rent.id], "figures": []},
    )
    assert proposal.action["params"]["txn_ids"] == [rent.id]
    assert proposals.snapshot(proposal)["action"] == proposal.action
