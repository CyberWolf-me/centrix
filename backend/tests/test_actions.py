"""Actions: carried out step by step with the user's yes, all or nothing, and taken back."""

import re
from datetime import UTC, date, datetime, timedelta

import money_support as support
import pytest
from money_support import CARD, balances, plain
from openpyxl import load_workbook

from app import actions
from app.actions import registry, runner
from app.actions.banking import OpenDeposit
from app.actions.base import ActionError
from app.actions.drafts import days_text, pack_path
from app.bank import service as bank
from app.calc.loan import annuity_payment
from app.db import Business
from app.lang import LANGS
from app.money.models import ActionLog, BankAccount, BankRule, Txn
from app.proposals import service as proposals


@pytest.fixture
def w(monkeypatch, tmp_path):
    for world in support.world(monkeypatch, tmp_path):
        world.offer = support.add_offer(world.db, world.business)
        yield world


def deposit(w, amount=4_000_000):
    return {
        "type": "open_deposit",
        "params": {"offer_id": w.offer.id, "amount": amount, "from": "card"},
    }


def carry_out(w, action, kind="idle_deposit"):
    """Propose, then approve as the user: returns (proposal, finished action)."""
    proposal = support.propose(w.db, w.business, action, kind=kind)
    entry = actions.execute(
        w.db, w.business, proposal, proposal.action, "user", proposals.snapshot(proposal)
    )
    return proposal, entry


def receipt_lines(entry) -> dict[str, str]:
    return {line["label"]: plain(line["value"]) for line in entry.receipt["lines"]}


def ledger(w):
    w.db.expire_all()
    return list(w.db.query(Txn).filter_by(business_id=w.business.id, source="bank"))


# ---------------------------------------------------------------- the deposit, start to finish


def started_lang(entry) -> str:
    """The language the action was carried out in."""
    return entry.approved_snapshot["lang"]


def test_an_approved_deposit_moves_exactly_the_amount(w):
    proposal, entry = carry_out(w, deposit(w))

    assert balances(w.db, w.business.id) == {"card": CARD - 4_000_000, "Flexible": 4_000_000}
    assert (entry.status, entry.decided_by, proposal.status) == ("done", "user", "done")
    assert re.fullmatch(r"CX-\d{4}-\d{6}", entry.receipt["reference"])
    assert entry.receipt["reference"].endswith(f"{entry.id:06d}")
    lines = receipt_lines(entry)
    assert lines["Where"] == "Practice bank"
    assert lines["Amount"] == "4 000 000 UZS"
    assert lines["Rate a year"] == "21%"
    assert lines["Left in “Main card”"] == "5 400 000 UZS"
    assert entry.approved_snapshot["action"] == deposit(w)
    assert entry.approved_snapshot["title"] == "Put idle money to work"
    assert all(step["at"] for step in entry.steps) and 3 <= len(entry.steps) <= 5
    (row,) = ledger(w)
    assert (row.direction, row.amount, row.balance_after) == ("out", 4_000_000, CARD - 4_000_000)

    left = runner._aware(entry.undo_until) - datetime.now(UTC)
    assert timedelta(minutes=14) < left <= timedelta(minutes=15)
    view = runner.view(entry)
    assert view["can_undo"] is True and view["undo_until"].endswith("Z")
    assert runner.views(w.db, w.business.id) == [view]


def test_the_browser_is_told_every_step_in_order(w):
    proposal = support.propose(w.db, w.business, deposit(w))
    before = support.last_event_id(w.db, w.business.id)
    entry = actions.execute(w.db, w.business, proposal, proposal.action, "user", {})
    told = support.events(w.db, w.business.id, before)

    steps = len(entry.steps)
    assert [kind for kind, _ in told] == [
        "proposal.updated",
        "action.started",
        *["action.step"] * steps,
        "bank.updated",
        "action.finished",
        "proposal.updated",
    ]
    payloads = [payload for _, payload in told]
    assert payloads[0] == {"id": proposal.id, "status": "executing"}
    started = payloads[1]["action"]
    assert set(started) == {"id", "proposal_id", "type", "title", "steps", "words"}
    assert set(started["words"]) == {"uz", "ru", "en"} - {started_lang(entry)}
    assert (started["id"], started["proposal_id"], started["type"]) == (
        entry.id,
        proposal.id,
        "open_deposit",
    )
    assert started["steps"] == [step["text"] for step in entry.steps]
    assert "Hamkorbank" in started["title"] and "4 000 000" in plain(started["title"])
    assert any("4 000 000" in plain(text) for text in started["steps"])
    assert payloads[2 : 2 + steps] == [
        {"action_id": entry.id, "index": index} for index in range(steps)
    ]
    assert [a["balance"] for a in payloads[-3]["accounts"]] == [CARD - 4_000_000, 4_000_000]
    finished = payloads[-2]
    assert (finished["action_id"], finished["status"]) == (entry.id, "done")
    assert finished["receipt"] == entry.receipt
    assert payloads[-1] == {"id": proposal.id, "status": "done"}


def test_undo_puts_everything_back_and_marks_the_proposal_undone(w):
    proposal, entry = carry_out(w, deposit(w))
    before = support.last_event_id(w.db, w.business.id)

    undone = actions.undo(w.db, w.business, entry.id)

    assert balances(w.db, w.business.id) == {"card": CARD}
    assert w.db.query(BankAccount).filter_by(kind="deposit").count() == 0
    assert ledger(w) == []  # as if it had not happened
    assert (undone.status, proposal.status) == ("undone", "undone")
    assert undone.undone_at is not None and runner.view(undone)["can_undo"] is False
    told = support.events(w.db, w.business.id, before)
    assert [kind for kind, _ in told] == ["bank.updated", "action.undone", "proposal.updated"]
    assert told[0][1]["accounts"][0]["balance"] == CARD
    assert told[1][1] == {"action_id": entry.id}
    assert told[2][1] == {"id": proposal.id, "status": "undone"}

    with pytest.raises(ActionError) as twice:
        actions.undo(w.db, w.business, entry.id)
    assert twice.value.status == 409


def test_undo_after_the_window_is_refused(w):
    proposal, entry = carry_out(w, deposit(w))
    entry.undo_until = datetime.now(UTC) - timedelta(seconds=1)
    w.db.commit()

    assert runner.view(entry)["can_undo"] is False
    with pytest.raises(ActionError) as late:
        actions.undo(w.db, w.business, entry.id)
    assert late.value.status == 409 and "15" in late.value.text("en")
    assert balances(w.db, w.business.id) == {"card": CARD - 4_000_000, "Flexible": 4_000_000}
    assert (entry.status, proposal.status) == ("done", "done")


def test_undo_of_an_unknown_action_or_another_workspace_is_refused(w):
    _, entry = carry_out(w, deposit(w))
    with pytest.raises(ActionError) as missing:
        actions.undo(w.db, w.business, 999)
    assert missing.value.status == 404
    other = Business(kind="personal", business_type="personal", language="en")
    w.db.add(other)
    w.db.commit()
    with pytest.raises(ActionError) as foreign:
        actions.undo(w.db, other, entry.id)
    assert foreign.value.status == 404


# ---------------------------------------------------------------- failures


def test_not_enough_money_fails_the_action_and_changes_nothing(w):
    proposal = support.propose(w.db, w.business, deposit(w, CARD + 600_000))
    before = support.last_event_id(w.db, w.business.id)
    entry = actions.execute(w.db, w.business, proposal, proposal.action, "user", {})

    assert balances(w.db, w.business.id) == {"card": CARD}
    assert w.db.query(BankAccount).count() == 1 and ledger(w) == []
    assert (entry.status, proposal.status) == ("failed", "failed")
    assert entry.undo == {} and entry.undo_until is None
    assert "Not enough money" in entry.receipt["error"]
    told = support.events(w.db, w.business.id, before)
    assert "bank.updated" not in [kind for kind, _ in told]
    finished = next(payload for kind, payload in told if kind == "action.finished")
    assert finished["status"] == "failed" and finished["message"] == entry.receipt["error"]
    assert told[-1] == ("proposal.updated", {"id": proposal.id, "status": "failed"})
    with pytest.raises(ActionError):
        actions.undo(w.db, w.business, entry.id)


def test_a_crash_half_way_still_ends_the_action_and_rolls_back(w, monkeypatch):
    real = OpenDeposit.run

    def crash(self, lang, reference):
        real(self, lang, reference)  # the money has moved inside the transaction ...
        raise RuntimeError("the lights went out")  # ... and then it breaks

    monkeypatch.setattr(OpenDeposit, "run", crash)
    proposal, entry = carry_out(w, deposit(w))

    assert balances(w.db, w.business.id) == {"card": CARD}
    assert ledger(w) == []
    assert (entry.status, proposal.status) == ("failed", "failed")
    assert entry.receipt["error"] == "The action could not be completed. Nothing was changed."
    assert "lights" not in str(entry.receipt)


def test_the_offer_s_own_limits_are_checked(w):
    _, entry = carry_out(w, deposit(w, 100_000))  # the offer starts at 500 000
    assert entry.status == "failed" and "500 000" in entry.receipt["error"]
    assert balances(w.db, w.business.id) == {"card": CARD}


def test_an_invalid_action_is_not_started_at_all(w):
    with pytest.raises(ActionError) as refused:
        actions.execute(w.db, w.business, None, {"type": "open_deposit", "params": {}}, "user", {})
    assert refused.value.status == 422
    assert w.db.query(ActionLog).count() == 0


def test_a_proposal_starts_one_action_however_often_it_is_approved(w):
    proposal = support.propose(w.db, w.business, deposit(w))
    first = actions.execute(w.db, w.business, proposal, proposal.action, "user", {})
    assert first.status == "done"
    for _ in range(2):  # a second click, or a second tab
        with pytest.raises(ActionError) as refused:
            actions.execute(w.db, w.business, proposal, proposal.action, "user", {})
        assert refused.value.status == 409
    assert w.db.query(ActionLog).count() == 1
    assert balances(w.db, w.business.id) == {"card": CARD - 4_000_000, "Flexible": 4_000_000}


def test_an_action_cut_off_by_a_restart_is_closed_later(w):
    proposal = support.propose(w.db, w.business, deposit(w))
    entry = runner.begin(w.db, w.business, proposal, proposal.action, "user", {})
    runner.recover(w.db, w.business.id)
    assert (entry.status, proposal.status) == ("running", "executing")  # still fresh

    entry.created_at = datetime.now(UTC) - timedelta(minutes=10)
    w.db.commit()
    runner.recover(w.db, w.business.id)
    assert (entry.status, proposal.status) == ("failed", "failed")
    assert balances(w.db, w.business.id) == {"card": CARD}


# ---------------------------------------------------------------- the other bank actions


def test_cancelling_a_subscription_and_undoing_it(w):
    for month in (9, 10, 11):
        support.add_txn(
            w.db,
            w.business,
            date(2026, month, 14),
            129_000,
            counterparty="Netflix",
            recurring_key="netflix",
        )
    proposal, entry = carry_out(
        w, {"type": "cancel_subscription", "params": {"recurring_key": "netflix"}}, "subscription"
    )
    assert (entry.status, entry.title) == ("done", "Stop the Netflix subscription")
    assert bank.cancelled(w.db, w.business.id) == [
        {"recurring_key": "netflix", "counterparty": "Netflix", "amount": 129_000}
    ]
    lines = receipt_lines(entry)
    assert (lines["A month"], lines["A year"]) == ("129 000 UZS", "1 548 000 UZS")
    assert balances(w.db, w.business.id) == {"card": CARD}

    before = support.last_event_id(w.db, w.business.id)
    actions.undo(w.db, w.business, entry.id)
    assert bank.cancelled(w.db, w.business.id) == []
    assert (entry.status, proposal.status) == ("undone", "undone")
    assert [kind for kind, _ in support.events(w.db, w.business.id, before)] == [
        "bank.updated",
        "action.undone",
        "proposal.updated",
    ]

    # Stopping it twice: the second action fails, the first stays.
    carry_out(w, {"type": "cancel_subscription", "params": {"recurring_key": "netflix"}}, "sub")
    _, again = carry_out(
        w, {"type": "cancel_subscription", "params": {"recurring_key": "netflix"}}, "sub"
    )
    assert again.status == "failed" and len(bank.cancelled(w.db, w.business.id)) == 1


def test_a_transfer_to_a_pot_and_its_undo(w):
    _, opened = carry_out(w, {"type": "open_pot", "params": {"name": "Trip", "purpose": "Summer"}})
    assert opened.status == "done" and balances(w.db, w.business.id) == {"card": CARD, "Trip": 0}

    _, moved = carry_out(
        w, {"type": "transfer", "params": {"from": "card", "to": "Trip", "amount": 750_000}}
    )
    assert balances(w.db, w.business.id) == {"card": CARD - 750_000, "Trip": 750_000}
    assert len(ledger(w)) == 1

    actions.undo(w.db, w.business, moved.id)
    assert balances(w.db, w.business.id) == {"card": CARD, "Trip": 0}
    assert ledger(w) == []
    actions.undo(w.db, w.business, opened.id)
    assert balances(w.db, w.business.id) == {"card": CARD}


def test_a_sweep_rule_and_its_undo(w):
    carry_out(w, deposit(w, 1_000_000))
    _, entry = carry_out(
        w, {"type": "set_sweep", "params": {"keep": 5_000_000, "to_account": "Flexible"}}, "sweep"
    )
    assert entry.status == "done"
    (rule,) = bank.rules(w.db, w.business.id)
    assert (rule["kind"], rule["params"]["keep"]) == ("sweep", 5_000_000)
    assert "5 000 000 UZS stays on the card" in receipt_lines(entry)["Rule"]
    assert balances(w.db, w.business.id)["card"] == CARD - 1_000_000  # a rule moves nothing now

    actions.undo(w.db, w.business, entry.id)
    assert bank.rules(w.db, w.business.id) == []

    _, to_card = carry_out(
        w, {"type": "set_sweep", "params": {"keep": 1, "to_account": "card"}}, "sweep"
    )
    assert to_card.status == "failed"


def test_ordering_a_cashback_card_moves_nothing_and_undo_removes_the_order(w):
    action = {
        "type": "order_card",
        "params": {"bank": "TBC Bank Uzbekistan", "name": "TBC Salom", "rate": 1},
    }
    proposal, entry = carry_out(w, action, "cashback_card")
    assert proposal.tier == "ask" and entry.status == "done"
    assert balances(w.db, w.business.id) == {"card": CARD} and ledger(w) == []
    (rule,) = bank.rules(w.db, w.business.id)
    assert (rule["kind"], rule["params"]["name"], rule["params"]["rate"]) == (
        "cashback",
        "TBC Salom",
        1,
    )
    assert receipt_lines(entry)["Cashback"] == "1% of purchases made through a terminal"

    actions.undo(w.db, w.business, entry.id)
    assert bank.rules(w.db, w.business.id) == []


def test_setting_money_aside_opens_the_pot_and_undo_removes_both(w):
    action = {"type": "set_setaside", "params": {"percent": 1, "pot": "Tax", "monthly": 570_000}}
    proposal, entry = carry_out(w, action, "tax_pot")
    assert proposal.tier == "auto" and entry.status == "done"
    assert balances(w.db, w.business.id) == {"card": CARD, "Tax": 0}
    (rule,) = bank.rules(w.db, w.business.id)
    assert (rule["kind"], rule["params"]["percent"], rule["params"]["pot_name"]) == (
        "setaside",
        1.0,
        "Tax",
    )
    assert receipt_lines(entry)["Of every receipt"] == "1%"

    actions.undo(w.db, w.business, entry.id)
    assert bank.rules(w.db, w.business.id) == []
    assert balances(w.db, w.business.id) == {"card": CARD}


def test_a_payment_is_scheduled_not_paid(w, monkeypatch):
    monkeypatch.setattr(bank, "today", lambda: date(2026, 11, 21))
    action = {
        "type": "schedule_payment",
        "params": {"to": "Landlord", "amount": 6_000_000, "date": "2026-12-01"},
    }
    _, entry = carry_out(w, action, "rent")
    assert entry.status == "done" and balances(w.db, w.business.id) == {"card": CARD}
    (rule,) = bank.rules(w.db, w.business.id)
    assert rule["params"] == {"to": "Landlord", "amount": 6_000_000, "date": "2026-12-01"}
    assert receipt_lines(entry)["Payment date"] == "1 December 2026"

    actions.undo(w.db, w.business, entry.id)
    assert w.db.query(BankRule).filter_by(active=True).count() == 0

    action["params"]["date"] = "2026-11-01"
    _, late = carry_out(w, action, "rent")
    assert late.status == "failed" and "passed" in late.receipt["error"]


def test_an_action_the_mandate_decided_is_recorded_as_such(w):
    action = {"type": "set_setaside", "params": {"percent": 1, "pot": "Tax", "monthly": 570_000}}
    entry = actions.execute(w.db, w.business, None, action, "mandate", {})
    assert (entry.status, entry.decided_by, entry.proposal_id) == ("done", "mandate", None)


# ---------------------------------------------------------------- drafts


def test_the_declaration_pack_lists_the_income_lines_with_totals(w):
    for month in (9, 10, 11):
        support.add_txn(
            w.db,
            w.business,
            date(2026, month, 10),
            4_500_000,
            "in",
            counterparty="Aziz T.",
            note="ijara",
        )
    support.add_txn(w.db, w.business, date(2026, 11, 5), 14_500_000, "in", tax_class="salary")
    support.add_txn(w.db, w.business, date(2025, 12, 10), 4_500_000, "in", note="ijara")

    action = {"type": "prepare_declaration", "params": {"year": 2026, "kind": "rent"}}
    _, entry = carry_out(w, action, "rent_tax")

    assert entry.status == "done" and entry.undo == {} and entry.undo_until is None
    assert runner.view(entry)["can_undo"] is False
    lines = receipt_lines(entry)
    assert (lines["Lines"], lines["Total"]) == ("3", "13 500 000 UZS")
    assert "Not sent to the tax office" in lines["Status"]
    download = entry.receipt["download"]
    assert download["path"] == f"/api/workspaces/{w.business.id}/packs/{download['name']}"
    path = pack_path(w.business.id, download["name"])
    assert path is not None and path.is_file()

    book = load_workbook(path)
    summary, rows = book.worksheets
    cells = [[c.value for c in row] for row in rows.iter_rows()]
    assert cells[0][1:] == ["Date", "Counterparty", "Note", "Amount, UZS"]
    assert [row[1] for row in cells[1:4]] == ["2026-09-10", "2026-10-10", "2026-11-10"]
    assert all(row[2] == "Aziz T." and row[4] == 4_500_000 for row in cells[1:4])
    assert cells[4][3:] == ["Total", 13_500_000]
    flat = [c for row in summary.iter_rows(values_only=True) for c in row]
    assert 13_500_000 in flat and 2026 in flat and "2026-10" in flat

    with pytest.raises(ActionError):
        actions.undo(w.db, w.business, entry.id)


def test_a_declaration_with_no_lines_fails_and_names_a_file_safely(w):
    _, entry = carry_out(
        w, {"type": "prepare_declaration", "params": {"year": 2026, "kind": "rent"}}, "rent_tax"
    )
    assert entry.status == "failed" and "No such lines" in entry.receipt["error"]
    for name in ("../app.sqlite", "..\\x.xlsx", "x.txt", "nothing-here.xlsx", ".xlsx"):
        assert pack_path(w.business.id, name) is None


@pytest.mark.parametrize(
    ("lang", "amount", "late"),
    [
        ("uz", "3 200 000 so'm", "9 kun"),
        ("ru", "3 200 000 сум", "9 дней"),
        ("en", "3 200 000 UZS", "9 days"),
    ],
)
def test_a_reminder_is_drafted_in_the_workspace_s_language_and_never_sent(
    monkeypatch, tmp_path, lang, amount, late
):
    for w in support.world(monkeypatch, tmp_path, kind="business", lang=lang):
        monkeypatch.setattr(bank, "today", lambda: date(2026, 11, 21))
        owed = support.add_receivable(w.db, w.business, due=date(2026, 11, 12))
        before = support.last_event_id(w.db, w.business.id)
        _, entry = carry_out(
            w, {"type": "send_reminder", "params": {"obligation_id": owed.id}}, "receivable"
        )

        text = plain(entry.receipt["text"])
        assert entry.status == "done" and entry.undo == {} and entry.undo_until is None
        assert amount in text and late in text and "Bon! kafe" in text
        assert any(plain(line["value"]) == text for line in entry.receipt["lines"])
        assert owed.status == "open" and balances(w.db, w.business.id) == {"card": CARD}
        kinds = [kind for kind, _ in support.events(w.db, w.business.id, before)]
        assert "bank.updated" not in kinds


def test_day_words():
    assert [days_text(n, "ru") for n in (1, 2, 5, 11, 21, 22, 112)] == [
        "1 день",
        "2 дня",
        "5 дней",
        "11 дней",
        "21 день",
        "22 дня",
        "112 дней",
    ]
    assert (days_text(1, "en"), days_text(9, "en"), days_text(9, "uz")) == (
        "1 day",
        "9 days",
        "9 kun",
    )


def test_a_reminder_is_only_for_money_owed_to_the_user(w):
    debt = support.add_receivable(w.db, w.business, kind="borrowed")
    _, entry = carry_out(w, {"type": "send_reminder", "params": {"obligation_id": debt.id}}, "x")
    assert entry.status == "failed"


def test_a_loan_application_is_a_draft_with_the_calculated_payment(w):
    loan = support.add_offer(
        w.db,
        w.business,
        kind="loan",
        bank="NBU",
        name="Mikroqarz",
        rate=24.0,
        term_months=60,
        min_amount=0,
        max_amount=100_000_000,
    )
    action = {
        "type": "loan_application",
        "params": {"offer_id": loan.id, "amount": 20_000_000, "months": 24},
    }
    entry = actions.execute(w.db, w.business, None, action, "user", {})

    assert entry.status == "done" and entry.undo == {} and entry.undo_until is None
    lines = receipt_lines(entry)
    payment = round(annuity_payment(20_000_000, 0.24, 24))
    assert lines["Monthly payment"] == plain(f"{payment:,}".replace(",", " ")) + " UZS"
    assert (lines["Bank"], lines["Term"]) == ("NBU", "24 months")
    assert lines["Status"] == "Draft: not submitted to the bank"
    assert balances(w.db, w.business.id) == {"card": CARD}

    action["params"]["months"] = 72
    assert actions.execute(w.db, w.business, None, action, "user", {}).status == "failed"


# ---------------------------------------------------------------- every executor


EXAMPLES = {
    "open_deposit": {"offer_id": 1, "amount": 4_000_000, "from": "card"},
    "transfer": {"from": "card", "to": "Trip", "amount": 500_000},
    "cancel_subscription": {"recurring_key": "netflix"},
    "set_sweep": {"keep": 5_000_000, "to_account": "Flexible"},
    "set_setaside": {"percent": 1, "pot": "Tax"},
    "open_pot": {"name": "Trip", "purpose": "Summer"},
    "order_card": {"bank": "TBC Bank Uzbekistan", "name": "TBC Salom", "rate": 1},
    "prepare_declaration": {"year": 2026, "kind": "rent"},
    "send_reminder": {"obligation_id": 1},
    "loan_application": {"offer_id": 2, "amount": 20_000_000, "months": 24},
    "schedule_payment": {"to": "Landlord", "amount": 6_000_000, "date": "2026-12-01"},
}


def test_there_is_an_example_for_every_action_type():
    assert set(EXAMPLES) == set(registry.REGISTRY)


@pytest.mark.parametrize("action_type", sorted(EXAMPLES))
def test_every_executor_describes_itself_in_three_languages(w, action_type):
    """Also before the things it names exist: describing must never fail."""
    executor = registry.build(
        w.db, w.business, {"type": action_type, "params": EXAMPLES[action_type]}
    )
    titles = {lang: executor.title(lang) for lang in LANGS}
    assert all(titles.values()) and len(set(titles.values())) == 3
    for lang in LANGS:
        steps = executor.steps(lang)
        assert 3 <= len(steps) <= 5
        assert all(step and len(step) <= 90 for step in steps)
    banned = ("demo", "fake", "example")
    text = " ".join([*titles.values(), *executor.steps("en")]).lower()
    assert not any(word in text for word in banned)
