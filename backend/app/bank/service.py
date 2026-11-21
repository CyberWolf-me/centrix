"""The practice bank: the card, deposits, pots, standing rules and stopped subscriptions.

Everything here works inside the caller's transaction: it flushes and never commits, so an
action that fails half way leaves nothing behind. Each operation checks what a bank would
check (the account exists and is open, the amount is positive, there is enough money), writes
a ledger row (`Txn` with `source="bank"`) when the card's money moves, and tells the browser
with `bank.updated {accounts}`. Amounts are whole so'm.
"""

from __future__ import annotations

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import Business
from app.events import publish
from app.lang import pick
from app.money.models import BankAccount, BankCancelled, BankRule, Txn

BANK_NAME = ("Amaliyot banki", "Учебный банк", "Practice bank")
CARD_NAME = ("Asosiy karta", "Основная карта", "Main card")
RULE_KINDS = ("sweep", "setaside", "scheduled", "cashback")
# Rules of these kinds replace the one already standing; scheduled payments add up.
_SINGLE = ("sweep", "setaside", "cashback")
# How the ledger files money moved between the user's own accounts: the tax class says it is
# neither income nor spending; the categories are the nearest ones in the fixed list
# (app/money/rules/categories.yaml has none for money put aside).
OWN_TRANSFER = "transfer"
CATEGORY_IN, CATEGORY_OUT = "transfer_in", "other"


class BankError(Exception):
    """The bank refused an operation; the text is for the user, in three languages."""

    def __init__(self, uz: str, ru: str, en: str):
        super().__init__(en)
        self.texts = (uz, ru, en)

    def text(self, lang: str | None) -> str:
        return pick(lang, *self.texts)


def today() -> date:
    return date.today()


def spaced(amount: int) -> str:
    """4000000 -> '4 000 000' (for the bank's own messages)."""
    return f"{amount:,}".replace(",", " ")


# ---------------------------------------------------------------- reading


def account_view(account: BankAccount) -> dict:
    return {
        "id": account.id,
        "kind": account.kind,
        "name": account.name,
        "bank": account.bank,
        "balance": account.balance,
        "rate": account.rate,
        "opened_on": account.opened_on.isoformat() if account.opened_on else None,
        "status": account.status,
    }


def accounts(db: Session, business_id: str) -> list[dict]:
    """Every account of the workspace, the card first, then in the order they were opened."""
    rows = db.scalars(
        select(BankAccount).where(BankAccount.business_id == business_id).order_by(BankAccount.id)
    ).all()
    return [account_view(a) for a in sorted(rows, key=lambda a: (a.kind != "card", a.id))]


def card(db: Session, business_id: str) -> BankAccount | None:
    """The workspace's open card, or None when it has none yet."""
    return db.scalars(
        select(BankAccount)
        .where(
            BankAccount.business_id == business_id,
            BankAccount.kind == "card",
            BankAccount.status == "open",
        )
        .order_by(BankAccount.id)
        .limit(1)
    ).first()


def sync_card(db: Session, business: Business) -> BankAccount:
    """The card; a workspace whose ledger came from a statement gets one with the
    statement's closing balance."""
    found = card(db, business.id)
    if found is not None:
        return found
    last = db.scalars(
        select(Txn)
        .where(
            Txn.business_id == business.id,
            Txn.account == "card",
            Txn.balance_after.is_not(None),
        )
        .order_by(Txn.date.desc(), Txn.id.desc())
        .limit(1)
    ).first()
    if last is not None:
        balance = last.balance_after or 0
    else:
        rows = db.execute(
            select(Txn.direction, Txn.amount).where(
                Txn.business_id == business.id, Txn.account == "card"
            )
        ).all()
        balance = sum(amount if direction == "in" else -amount for direction, amount in rows)
    found = BankAccount(
        business_id=business.id,
        kind="card",
        name=pick(business.language, *CARD_NAME),
        bank=pick(business.language, *BANK_NAME),
        balance=max(0, balance),
        opened_on=today(),
    )
    db.add(found)
    db.flush()
    notify(db, business.id)
    return found


def find(db: Session, business_id: str, ref: str | int | BankAccount) -> BankAccount:
    """An open account by reference: "card", an account id, or an account's name."""
    if isinstance(ref, BankAccount):
        account = ref
    elif str(ref).strip().lower() == "card":
        account = card(db, business_id)
    elif str(ref).strip().isdigit():
        account = db.get(BankAccount, int(str(ref).strip()))
    else:
        name = str(ref).strip().casefold()
        rows = db.scalars(
            select(BankAccount)
            .where(BankAccount.business_id == business_id, BankAccount.status == "open")
            .order_by(BankAccount.id)
        ).all()
        account = next((a for a in rows if a.name.strip().casefold() == name), None)
    if account is None or account.business_id != business_id:
        raise BankError(
            f"Bunday hisob topilmadi: {ref}",
            f"Такой счёт не найден: {ref}",
            f"There is no such account: {ref}",
        )
    if account.status != "open":
        raise BankError(
            f"«{account.name}» hisobi yopilgan",
            f"Счёт «{account.name}» закрыт",
            f"The account “{account.name}” is closed",
        )
    return account


def rule_view(rule: BankRule) -> dict:
    return {"id": rule.id, "kind": rule.kind, "params": rule.params, "active": rule.active}


def rules(db: Session, business_id: str) -> list[dict]:
    """The standing instructions in force."""
    rows = db.scalars(
        select(BankRule)
        .where(BankRule.business_id == business_id, BankRule.active.is_(True))
        .order_by(BankRule.id)
    )
    return [rule_view(r) for r in rows]


def cancelled(db: Session, business_id: str) -> list[dict]:
    """The recurring payments the user stopped."""
    rows = db.scalars(
        select(BankCancelled)
        .where(BankCancelled.business_id == business_id)
        .order_by(BankCancelled.id)
    )
    return [
        {"recurring_key": c.recurring_key, "counterparty": c.counterparty, "amount": c.amount}
        for c in rows
    ]


def notify(db: Session, business_id: str) -> None:
    db.flush()
    publish(db, business_id, "bank.updated", {"accounts": accounts(db, business_id)})


# ---------------------------------------------------------------- moving money


def _positive(amount: int) -> None:
    if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
        raise BankError(
            "Summa noldan katta butun son bo'lishi kerak",
            "Сумма должна быть целым числом больше нуля",
            "The amount must be a whole number above zero",
        )


def _enough(account: BankAccount, amount: int) -> None:
    if account.balance < amount:
        raise BankError(
            f"«{account.name}» hisobida mablag' yetarli emas: {spaced(account.balance)} so'm "
            f"bor, {spaced(amount)} so'm kerak",
            f"На счёте «{account.name}» недостаточно средств: есть {spaced(account.balance)} "
            f"сум, нужно {spaced(amount)} сум",
            f"Not enough money in “{account.name}”: it has {spaced(account.balance)} UZS, "
            f"{spaced(amount)} UZS is needed",
        )


def _ledger(
    db: Session,
    business: Business,
    account: BankAccount,
    direction: str,
    amount: int,
    other: BankAccount,
) -> Txn:
    """The card's statement line for money moved to or from another of the user's accounts."""
    lang = business.language
    row = Txn(
        business_id=business.id,
        date=today(),
        amount=amount,
        direction=direction,
        counterparty=f"{other.name} ({other.bank})" if other.bank else other.name,
        note=pick(
            lang,
            "O'z hisoblari orasida o'tkazma",
            "Перевод между своими счетами",
            "Transfer between own accounts",
        ),
        channel="transfer",
        source="bank",
        account="card",
        category=CATEGORY_IN if direction == "in" else CATEGORY_OUT,
        lane="business" if business.kind == "business" else "personal",
        tax_class=OWN_TRANSFER,
        confidence=1.0,
        needs_review=False,
        balance_after=account.balance,
        raw={"bank_account_id": other.id},
    )
    db.add(row)
    return row


def move(
    db: Session,
    business: Business,
    source: str | int | BankAccount,
    target: str | int | BankAccount,
    amount: int,
    record: bool = True,
) -> list[Txn]:
    """Move money between two open accounts. A building block: it does not publish.

    `record=False` leaves the ledger alone (used when an action is undone: its own ledger
    rows are removed instead, as if it had not happened).
    """
    _positive(amount)
    src = find(db, business.id, source)
    dst = find(db, business.id, target)
    if src.id == dst.id:
        raise BankError(
            "Pulni hisobning o'ziga o'tkazib bo'lmaydi",
            "Нельзя перевести деньги на тот же счёт",
            "Money cannot be moved to the same account",
        )
    _enough(src, amount)
    src.balance -= amount
    dst.balance += amount
    written: list[Txn] = []
    if record:
        if src.kind == "card":
            written.append(_ledger(db, business, src, "out", amount, dst))
        if dst.kind == "card":
            written.append(_ledger(db, business, dst, "in", amount, src))
    db.flush()
    return written


def transfer(
    db: Session,
    business: Business,
    *,
    source: str | int | BankAccount,
    target: str | int | BankAccount,
    amount: int,
) -> list[Txn]:
    """Move money between the user's accounts; returns the ledger rows written."""
    written = move(db, business, source, target, amount)
    notify(db, business.id)
    return written


def open_deposit(
    db: Session,
    business: Business,
    *,
    amount: int,
    bank: str,
    name: str,
    rate: float | None,
    source: str | int | BankAccount = "card",
    meta: dict | None = None,
) -> tuple[BankAccount, list[Txn]]:
    """Open a deposit and fund it from `source` (the card unless told otherwise)."""
    _positive(amount)
    src = find(db, business.id, source)
    _enough(src, amount)
    deposit = BankAccount(
        business_id=business.id,
        kind="deposit",
        name=name.strip() or pick(business.language, "Omonat", "Вклад", "Deposit"),
        bank=bank,
        balance=0,
        rate=rate,
        opened_on=today(),
        meta=meta or {},
    )
    db.add(deposit)
    db.flush()
    written = move(db, business, src, deposit, amount)
    notify(db, business.id)
    return deposit, written


def close_deposit(
    db: Session,
    business: Business,
    account_id: int,
    to: str | int | BankAccount = "card",
) -> list[Txn]:
    """Close a deposit or a pot: its money goes to `to` and the account stays as closed."""
    account = find(db, business.id, account_id)
    if account.kind == "card":
        raise BankError(
            "Kartani bu yerda yopib bo'lmaydi",
            "Карту здесь закрыть нельзя",
            "The card cannot be closed here",
        )
    written = move(db, business, account, to, account.balance) if account.balance else []
    account.status = "closed"
    notify(db, business.id)
    return written


def open_pot(db: Session, business: Business, *, name: str, purpose: str = "") -> BankAccount:
    """Open an empty pot next to the card."""
    name = name.strip()
    if not name:
        raise BankError(
            "Jamg'arma nomini kiriting", "Укажите название копилки", "Give the pot a name"
        )
    taken = db.scalars(
        select(BankAccount).where(
            BankAccount.business_id == business.id,
            BankAccount.kind == "pot",
            BankAccount.status == "open",
        )
    ).all()
    if any(p.name.strip().casefold() == name.casefold() for p in taken):
        raise BankError(
            f"«{name}» nomli jamg'arma allaqachon bor",
            f"Копилка «{name}» уже есть",
            f"There is already a pot called “{name}”",
        )
    own = card(db, business.id)
    pot = BankAccount(
        business_id=business.id,
        kind="pot",
        name=name,
        bank=own.bank if own else pick(business.language, *BANK_NAME),
        balance=0,
        opened_on=today(),
        meta={"purpose": purpose.strip()},
    )
    db.add(pot)
    notify(db, business.id)
    return pot


def forget(db: Session, business_id: str, txn_ids: list[int]) -> None:
    """Remove ledger rows the bank itself wrote (an undone action never happened)."""
    if txn_ids:
        db.execute(
            delete(Txn).where(
                Txn.business_id == business_id, Txn.source == "bank", Txn.id.in_(txn_ids)
            )
        )


# ---------------------------------------------------------------- standing rules


def set_rule(
    db: Session, business: Business, kind: str, params: dict
) -> tuple[BankRule, list[int]]:
    """Add a standing instruction. A new sweep or set-aside rule takes the place of the one
    in force; returns the rule and the ids of the rules it replaced."""
    if kind not in RULE_KINDS:
        raise BankError(
            f"Bunday qoida turi yo'q: {kind}",
            f"Такого вида правила нет: {kind}",
            f"There is no such kind of rule: {kind}",
        )
    replaced: list[int] = []
    if kind in _SINGLE:
        for old in db.scalars(
            select(BankRule).where(
                BankRule.business_id == business.id,
                BankRule.kind == kind,
                BankRule.active.is_(True),
            )
        ):
            old.active = False
            replaced.append(old.id)
    rule = BankRule(business_id=business.id, kind=kind, params=params, active=True)
    db.add(rule)
    notify(db, business.id)
    return rule, replaced


def remove_rule(
    db: Session,
    business: Business,
    rule_id: int,
    restore: list[int] | None = None,
    announce: bool = True,
) -> None:
    """Switch a rule off; `restore` switches back on the rules it had replaced.
    `announce=False` leaves telling the browser to the caller."""
    rule = db.get(BankRule, rule_id)
    if rule is None or rule.business_id != business.id or not rule.active:
        raise BankError(
            "Bu qoida allaqachon o'chirilgan",
            "Это правило уже отключено",
            "This rule is already switched off",
        )
    rule.active = False
    for old_id in restore or []:
        old = db.get(BankRule, old_id)
        if old is not None and old.business_id == business.id:
            old.active = True
    if announce:
        notify(db, business.id)


# ---------------------------------------------------------------- subscriptions


def _stopped(db: Session, business_id: str, recurring_key: str) -> list[BankCancelled]:
    return list(
        db.scalars(
            select(BankCancelled).where(
                BankCancelled.business_id == business_id,
                BankCancelled.recurring_key == recurring_key,
            )
        )
    )


def recurring_payment(db: Session, business_id: str, recurring_key: str) -> Txn | None:
    """The latest ledger row of a recurring payment: who is paid and how much."""
    return db.scalars(
        select(Txn)
        .where(Txn.business_id == business_id, Txn.recurring_key == recurring_key)
        .order_by(Txn.date.desc(), Txn.id.desc())
        .limit(1)
    ).first()


def cancel_recurring(
    db: Session,
    business: Business,
    recurring_key: str,
    counterparty: str | None = None,
    amount: int | None = None,
) -> BankCancelled:
    """Stop a recurring payment. Who is paid and how much come from the ledger unless given."""
    recurring_key = recurring_key.strip()
    if not recurring_key:
        raise BankError(
            "Qaysi to'lovni to'xtatish ko'rsatilmagan",
            "Не указано, какой платёж остановить",
            "It is not said which payment to stop",
        )
    if _stopped(db, business.id, recurring_key):
        raise BankError(
            "Bu to'lov allaqachon to'xtatilgan",
            "Этот платёж уже остановлен",
            "This payment is already stopped",
        )
    last = recurring_payment(db, business.id, recurring_key)
    row = BankCancelled(
        business_id=business.id,
        recurring_key=recurring_key,
        counterparty=counterparty or (last.counterparty if last else recurring_key),
        amount=amount if amount is not None else (last.amount if last else 0),
    )
    db.add(row)
    notify(db, business.id)
    return row


def restore_recurring(
    db: Session, business: Business, recurring_key: str, announce: bool = True
) -> None:
    """Let a stopped recurring payment run again."""
    rows = _stopped(db, business.id, recurring_key.strip())
    if not rows:
        raise BankError(
            "Bu to'lov to'xtatilmagan",
            "Этот платёж не был остановлен",
            "This payment is not stopped",
        )
    for row in rows:
        db.delete(row)
    if announce:
        notify(db, business.id)
