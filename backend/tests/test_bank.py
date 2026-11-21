"""The practice bank: every operation checks first, moves whole so'm and keeps the ledger true."""

from datetime import date

import money_support as support
import pytest
from money_support import CARD, balances

from app.bank import service as bank
from app.bank.service import BankError
from app.money.models import BankAccount, BankCancelled, Txn


@pytest.fixture
def w(monkeypatch, tmp_path):
    yield from support.world(monkeypatch, tmp_path)


def ledger(db, business_id):
    db.expire_all()
    return list(db.query(Txn).filter_by(business_id=business_id).order_by(Txn.id))


def test_accounts_are_listed_card_first_with_the_agreed_fields(w):
    bank.open_pot(w.db, w.business, name="Tax", purpose="taxes")
    w.db.commit()
    accounts = bank.accounts(w.db, w.business.id)
    assert [a["kind"] for a in accounts] == ["card", "pot"]
    assert set(accounts[0]) == {
        "id",
        "kind",
        "name",
        "bank",
        "balance",
        "rate",
        "opened_on",
        "status",
    }
    assert accounts[0]["balance"] == CARD and accounts[0]["opened_on"] == "2026-09-01"
    assert bank.card(w.db, w.business.id).id == accounts[0]["id"]


def test_opening_a_deposit_moves_exactly_the_amount_and_writes_the_ledger(w):
    before = support.last_event_id(w.db, w.business.id)
    deposit, written = bank.open_deposit(
        w.db, w.business, amount=4_000_000, bank="Hamkorbank", name="Flexible", rate=21.0
    )
    w.db.commit()

    assert balances(w.db, w.business.id) == {"card": CARD - 4_000_000, "Flexible": 4_000_000}
    assert (deposit.kind, deposit.rate, deposit.status) == ("deposit", 21.0, "open")
    (row,) = ledger(w.db, w.business.id)
    assert [t.id for t in written] == [row.id]
    assert (row.amount, row.direction, row.source, row.account) == (
        4_000_000,
        "out",
        "bank",
        "card",
    )
    assert row.tax_class == "transfer" and row.balance_after == CARD - 4_000_000
    assert "Flexible" in row.counterparty and row.lane == "personal"

    (event,) = support.events(w.db, w.business.id, before)
    assert event[0] == "bank.updated"
    assert [a["balance"] for a in event[1]["accounts"]] == [CARD - 4_000_000, 4_000_000]


def test_a_deposit_larger_than_the_card_is_refused_and_nothing_changes(w):
    with pytest.raises(BankError) as refused:
        bank.open_deposit(
            w.db, w.business, amount=CARD + 1, bank="Hamkorbank", name="Flexible", rate=21.0
        )
    w.db.rollback()
    assert "Not enough money" in refused.value.text("en")
    assert "yetarli emas" in refused.value.text("uz")
    assert "недостаточно" in refused.value.text("ru")
    assert balances(w.db, w.business.id) == {"card": CARD}
    assert ledger(w.db, w.business.id) == []


@pytest.mark.parametrize("amount", [0, -5, 1.5, True])
def test_amounts_must_be_whole_and_positive(w, amount):
    bank.open_pot(w.db, w.business, name="Trip")
    with pytest.raises(BankError):
        bank.transfer(w.db, w.business, source="card", target="Trip", amount=amount)
    w.db.rollback()
    assert balances(w.db, w.business.id) == {"card": CARD}


def test_transfer_to_a_pot_and_back(w):
    pot = bank.open_pot(w.db, w.business, name="Trip")
    bank.transfer(w.db, w.business, source="card", target="trip", amount=1_500_000)
    w.db.commit()
    assert balances(w.db, w.business.id) == {"card": CARD - 1_500_000, "Trip": 1_500_000}

    bank.transfer(w.db, w.business, source=pot.id, target="card", amount=500_000)
    w.db.commit()
    assert balances(w.db, w.business.id) == {"card": CARD - 1_000_000, "Trip": 1_000_000}
    rows = ledger(w.db, w.business.id)
    assert [(t.direction, t.amount, t.balance_after) for t in rows] == [
        ("out", 1_500_000, CARD - 1_500_000),
        ("in", 500_000, CARD - 1_000_000),
    ]
    assert [t.category for t in rows] == ["other", "transfer_in"]


def test_transfers_need_two_different_open_accounts_of_this_workspace(w):
    pot = bank.open_pot(w.db, w.business, name="Trip")
    w.db.commit()
    for source, target in (("card", "card"), ("card", "Nowhere"), ("card", 999), (pot.id, "card")):
        with pytest.raises(BankError):
            bank.transfer(w.db, w.business, source=source, target=target, amount=1)
        w.db.rollback()
    bank.close_deposit(w.db, w.business, pot.id)
    w.db.commit()
    with pytest.raises(BankError) as closed:
        bank.transfer(w.db, w.business, source="card", target=pot.id, amount=1)
    assert "closed" in closed.value.text("en")


def test_an_account_of_another_workspace_cannot_be_reached(w):
    other = BankAccount(business_id=w.business.id, kind="pot", name="Mine", balance=0)
    w.db.add(other)
    w.db.commit()
    other.business_id = "someone-else"
    with pytest.raises(BankError):
        bank.find(w.db, w.business.id, other)


def test_closing_a_deposit_returns_the_money_and_keeps_the_account_as_closed(w):
    deposit, _ = bank.open_deposit(
        w.db, w.business, amount=2_000_000, bank="Hamkorbank", name="Flexible", rate=21.0
    )
    bank.close_deposit(w.db, w.business, deposit.id)
    w.db.commit()
    assert balances(w.db, w.business.id) == {"card": CARD}
    assert w.db.get(BankAccount, deposit.id).status == "closed"
    assert [t.direction for t in ledger(w.db, w.business.id)] == ["out", "in"]
    with pytest.raises(BankError):
        bank.close_deposit(w.db, w.business, bank.card(w.db, w.business.id).id)


def test_a_pot_needs_a_name_nobody_else_has(w):
    pot = bank.open_pot(w.db, w.business, name="Tax", purpose="for the tax office")
    assert (pot.kind, pot.balance, pot.meta) == ("pot", 0, {"purpose": "for the tax office"})
    for name in ("tax", "  ", ""):
        with pytest.raises(BankError):
            bank.open_pot(w.db, w.business, name=name)


def test_a_new_sweep_rule_replaces_the_old_one_and_removing_it_brings_the_old_back(w):
    first, replaced = bank.set_rule(w.db, w.business, "sweep", {"keep": 5_000_000})
    assert replaced == []
    second, replaced = bank.set_rule(w.db, w.business, "sweep", {"keep": 6_000_000})
    assert replaced == [first.id]
    bank.set_rule(w.db, w.business, "scheduled", {"to": "Landlord", "amount": 1})
    bank.set_rule(w.db, w.business, "scheduled", {"to": "Internet", "amount": 2})
    w.db.commit()
    assert [(r["kind"], r["params"].get("keep")) for r in bank.rules(w.db, w.business.id)] == [
        ("sweep", 6_000_000),
        ("scheduled", None),
        ("scheduled", None),
    ]

    bank.remove_rule(w.db, w.business, second.id, restore=replaced)
    w.db.commit()
    assert [r["id"] for r in bank.rules(w.db, w.business.id) if r["kind"] == "sweep"] == [first.id]
    with pytest.raises(BankError):
        bank.remove_rule(w.db, w.business, second.id)
    with pytest.raises(BankError):
        bank.set_rule(w.db, w.business, "weekly", {})


def test_stopping_a_recurring_payment_and_letting_it_run_again(w):
    support.add_txn(
        w.db,
        w.business,
        date(2026, 10, 14),
        129_000,
        counterparty="Netflix",
        recurring_key="netflix",
    )
    support.add_txn(
        w.db,
        w.business,
        date(2026, 11, 14),
        129_000,
        counterparty="Netflix",
        recurring_key="netflix",
    )
    stopped = bank.cancel_recurring(w.db, w.business, "netflix")
    w.db.commit()
    assert (stopped.counterparty, stopped.amount) == ("Netflix", 129_000)
    assert bank.cancelled(w.db, w.business.id) == [
        {"recurring_key": "netflix", "counterparty": "Netflix", "amount": 129_000}
    ]
    with pytest.raises(BankError):
        bank.cancel_recurring(w.db, w.business, "netflix")

    bank.restore_recurring(w.db, w.business, "netflix")
    w.db.commit()
    assert w.db.query(BankCancelled).count() == 0
    with pytest.raises(BankError):
        bank.restore_recurring(w.db, w.business, "netflix")


def test_a_workspace_built_from_a_statement_gets_a_card_at_the_closing_balance(w):
    card = bank.card(w.db, w.business.id)
    w.db.delete(card)
    w.db.commit()
    assert bank.card(w.db, w.business.id) is None
    support.add_txn(w.db, w.business, date(2026, 11, 5), 14_500_000, "in", balance_after=15_000_000)
    support.add_txn(w.db, w.business, date(2026, 11, 19), 300_000, "out", balance_after=7_250_000)

    made = bank.sync_card(w.db, w.business)
    w.db.commit()
    assert (made.kind, made.balance, made.name) == ("card", 7_250_000, "Main card")
    assert bank.sync_card(w.db, w.business).id == made.id  # and only once
