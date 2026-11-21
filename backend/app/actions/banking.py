"""Actions that change the practice bank: deposits, transfers, pots, rules, subscriptions.

Each executor checks, changes the bank through `app.bank.service` (which keeps the ledger true
and tells the browser) and says, as data, how to take the change back.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.actions.base import (
    Action,
    ActionError,
    Outcome,
    day,
    line,
    percent,
    practice_bank_line,
    som,
)
from app.bank import service as bank
from app.bank.service import BankError
from app.db import Business
from app.lang import at_home, known, pick
from app.money.models import BankAccount, Offer

CARD_WORD = ("karta", "карта", "card")


def account_name(db: Session, business: Business, ref: str | int, lang: str) -> str:
    """How an account reference reads to the user, even when the account is not there."""
    try:
        return known(bank.find(db, business.id, ref).name, lang)
    except BankError:
        return pick(lang, *CARD_WORD) if str(ref).strip().lower() == "card" else str(ref)


def find_offer(db: Session, business: Business, offer_id: int, kind: str) -> Offer | None:
    offer = db.get(Offer, offer_id)
    if offer is None or offer.business_id != business.id or offer.kind != kind:
        return None
    return offer


def check_offer_amount(offer: Offer, amount: int) -> None:
    """The product's own limits on the amount."""
    if amount < offer.min_amount:
        raise ActionError(
            f"Eng kam summa: {bank.spaced(offer.min_amount)} so'm",
            f"Минимальная сумма: {bank.spaced(offer.min_amount)} сум",
            f"The smallest amount is {bank.spaced(offer.min_amount)} UZS",
        )
    if offer.max_amount is not None and amount > offer.max_amount:
        raise ActionError(
            f"Eng ko'p summa: {bank.spaced(offer.max_amount)} so'm",
            f"Максимальная сумма: {bank.spaced(offer.max_amount)} сум",
            f"The largest amount is {bank.spaced(offer.max_amount)} UZS",
        )


def months_text(months: int, lang: str) -> str:
    return pick(lang, f"{months} oy", f"{months} мес.", f"{months} months")


CHECK_BALANCES = (
    "Yangi qoldiqlarni tekshiryapman",
    "Проверяю новые остатки",
    "Checking the new balances",
)


# ---------------------------------------------------------------- open_deposit


class OpenDepositParams(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    offer_id: int
    amount: int = Field(gt=0)
    source: str | int = Field("card", alias="from")


class OpenDeposit(Action):
    type = "open_deposit"
    Params = OpenDepositParams
    amount_editable = True

    def _bank(self, lang: str) -> str:
        offer = find_offer(self.db, self.business, self.p.offer_id, "deposit")
        return offer.bank if offer else pick(lang, "bank", "банк", "the bank")

    def title(self, lang: str) -> str:
        bank_name, amount = self._bank(lang), som(self.p.amount, lang)
        return pick(
            lang,
            f"{bank_name} omonatiga {amount} qo'yish",
            f"Положить {amount} на вклад в {bank_name}",
            f"Put {amount} on a deposit at {bank_name}",
        )

    def steps(self, lang: str) -> list[str]:
        offer = find_offer(self.db, self.business, self.p.offer_id, "deposit")
        bank_name, amount = self._bank(lang), som(self.p.amount, lang)
        source = account_name(self.db, self.business, self.p.source, lang)
        rate = f", {percent(offer.rate, lang)}" if offer else ""
        return [
            pick(
                lang,
                f"{bank_name} omonati shartlarini tekshiryapman",
                f"Проверяю условия вклада в {bank_name}",
                f"Checking the terms of the deposit at {bank_name}",
            ),
            pick(
                lang,
                f"Omonatni ochyapman{rate and rate + ' yillik'}",
                f"Открываю вклад{rate and rate + ' годовых'}",
                f"Opening the deposit{rate and rate + ' a year'}",
            ),
            pick(
                lang,
                f"{amount}ni «{source}» hisobidan o'tkazyapman",
                f"Перевожу {amount} со счёта «{source}»",
                f"Moving {amount} from “{source}”",
            ),
            pick(lang, *CHECK_BALANCES),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        offer = find_offer(self.db, self.business, self.p.offer_id, "deposit")
        if offer is None:
            raise ActionError(
                "Bu omonat taklifi topilmadi",
                "Это предложение по вкладу не найдено",
                "This deposit offer was not found",
            )
        check_offer_amount(offer, self.p.amount)
        source = bank.find(self.db, self.business.id, self.p.source)
        deposit, written = bank.open_deposit(
            self.db,
            self.business,
            amount=self.p.amount,
            bank=offer.bank,
            name=offer.name or pick(lang, "Omonat", "Вклад", "Deposit"),
            rate=offer.rate,
            source=source,
            meta={
                "offer_id": offer.id,
                "term_months": offer.term_months,
                "flexible": offer.flexible,
                "capitalised": offer.capitalised,
                "url": offer.url,
            },
        )
        lines = [
            practice_bank_line(lang),
            # The product's name stays out of a receipt in another alphabet than its own.
            line(
                pick(lang, "Omonat", "Вклад", "Deposit"),
                f"{offer.bank}: {deposit.name}"
                if at_home(f"«{deposit.name}»", lang)
                else offer.bank,
            ),
            line(
                pick(lang, "Yillik stavka", "Ставка в год", "Rate a year"),
                percent(offer.rate, lang),
            ),
        ]
        if offer.term_months:
            lines.append(
                line(pick(lang, "Muddat", "Срок", "Term"), months_text(offer.term_months, lang))
            )
        lines += [
            line(pick(lang, "Summa", "Сумма", "Amount"), som(self.p.amount, lang)),
            line(
                pick(
                    lang,
                    f"«{source.name}» qoldig'i",
                    f"Остаток «{source.name}»",
                    f"Left in “{source.name}”",
                ),
                som(source.balance, lang),
            ),
            line(
                pick(lang, "Ochilgan sana", "Дата открытия", "Opened on"),
                day(deposit.opened_on, lang),
            ),
        ]
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={
                "type": "close_deposit",
                "params": {
                    "account_id": deposit.id,
                    "to": source.id,
                    "txn_ids": [t.id for t in written],
                },
            },
        )


def undo_open_deposit(db: Session, business: Business, params: dict) -> None:
    """The money goes back where it came from; the deposit and its ledger rows are removed."""
    deposit = bank.find(db, business.id, params["account_id"])
    if deposit.balance:
        bank.move(db, business, deposit, params["to"], deposit.balance, record=False)
    db.delete(deposit)
    bank.forget(db, business.id, params.get("txn_ids", []))


# ---------------------------------------------------------------- transfer


class TransferParams(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    source: str | int = Field(alias="from")
    target: str | int = Field(alias="to")
    amount: int = Field(gt=0)


class Transfer(Action):
    type = "transfer"
    Params = TransferParams
    amount_editable = True
    target = ("from", "to")

    def _names(self, lang: str) -> tuple[str, str]:
        return (
            account_name(self.db, self.business, self.p.source, lang),
            account_name(self.db, self.business, self.p.target, lang),
        )

    def title(self, lang: str) -> str:
        (source, target), amount = self._names(lang), som(self.p.amount, lang)
        return pick(
            lang,
            f"{amount}ni «{source}»dan «{target}»ga o'tkazish",
            f"Перевести {amount} со счёта «{source}» на «{target}»",
            f"Move {amount} from “{source}” to “{target}”",
        )

    def steps(self, lang: str) -> list[str]:
        (source, target), amount = self._names(lang), som(self.p.amount, lang)
        return [
            pick(
                lang,
                f"«{source}» qoldig'ini tekshiryapman",
                f"Проверяю остаток на счёте «{source}»",
                f"Checking the balance of “{source}”",
            ),
            pick(
                lang,
                f"{amount}ni «{target}»ga o'tkazyapman",
                f"Перевожу {amount} на «{target}»",
                f"Moving {amount} to “{target}”",
            ),
            pick(lang, *CHECK_BALANCES),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        source = bank.find(self.db, self.business.id, self.p.source)
        target = bank.find(self.db, self.business.id, self.p.target)
        written = bank.transfer(
            self.db, self.business, source=source, target=target, amount=self.p.amount
        )
        left = pick(lang, "qoldig'i", "остаток", "balance")
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Qayerdan", "Откуда", "From"), source.name),
            line(pick(lang, "Qayerga", "Куда", "To"), target.name),
            line(pick(lang, "Summa", "Сумма", "Amount"), som(self.p.amount, lang)),
            line(f"«{source.name}»: {left}", som(source.balance, lang)),
            line(f"«{target.name}»: {left}", som(target.balance, lang)),
        ]
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={
                "type": "transfer_back",
                "params": {
                    "from": target.id,
                    "to": source.id,
                    "amount": self.p.amount,
                    "txn_ids": [t.id for t in written],
                },
            },
        )


def undo_transfer(db: Session, business: Business, params: dict) -> None:
    bank.move(db, business, params["from"], params["to"], params["amount"], record=False)
    bank.forget(db, business.id, params.get("txn_ids", []))


# ---------------------------------------------------------------- cancel_subscription


class CancelSubscriptionParams(BaseModel):
    recurring_key: str = Field(min_length=1, max_length=80)
    # Who is paid and how much a month; read from the ledger when not given.
    counterparty: str | None = None
    amount: int | None = Field(None, ge=0)


class CancelSubscription(Action):
    type = "cancel_subscription"
    Params = CancelSubscriptionParams
    target = ("recurring_key",)

    @classmethod
    def moves(cls, params: BaseModel) -> int:
        return 0  # stopping a payment moves no money

    def _payment(self) -> tuple[str, int]:
        last = bank.recurring_payment(self.db, self.business.id, self.p.recurring_key)
        name = self.p.counterparty or (last.counterparty if last else self.p.recurring_key)
        amount = self.p.amount if self.p.amount is not None else (last.amount if last else 0)
        return name, amount

    def title(self, lang: str) -> str:
        name, _ = self._payment()
        return pick(
            lang,
            f"{name} obunasini to'xtatish",
            f"Остановить подписку {name}",
            f"Stop the {name} subscription",
        )

    def steps(self, lang: str) -> list[str]:
        name, amount = self._payment()
        monthly = f" ({som(amount, lang)} {pick(lang, 'oyiga', 'в месяц', 'a month')})"
        return [
            pick(
                lang,
                f"Kartangizdagi {name} to'lovini topyapman",
                f"Нахожу платёж {name} на вашей карте",
                f"Finding the {name} payment on your card",
            ),
            pick(
                lang,
                f"Avtomatik to'lovni to'xtatyapman{monthly if amount else ''}",
                f"Останавливаю автоплатёж{monthly if amount else ''}",
                f"Stopping the automatic payment{monthly if amount else ''}",
            ),
            pick(
                lang,
                "Endi yechilmasligini tekshiryapman",
                "Проверяю, что списаний больше не будет",
                "Checking it will not be charged again",
            ),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        name, amount = self._payment()
        bank.cancel_recurring(
            self.db, self.business, self.p.recurring_key, counterparty=name, amount=amount
        )
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Obuna", "Подписка", "Subscription"), name),
        ]
        if amount:
            lines += [
                line(pick(lang, "Oyiga", "В месяц", "A month"), som(amount, lang)),
                line(pick(lang, "Yiliga", "В год", "A year"), som(amount * 12, lang)),
            ]
        lines.append(
            line(
                pick(lang, "To'xtatilgan sana", "Остановлена", "Stopped on"),
                day(bank.today(), lang),
            )
        )
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={
                "type": "restore_subscription",
                "params": {"recurring_key": self.p.recurring_key},
            },
        )


def undo_cancel_subscription(db: Session, business: Business, params: dict) -> None:
    bank.restore_recurring(db, business, params["recurring_key"], announce=False)


# ---------------------------------------------------------------- set_sweep


class SetSweepParams(BaseModel):
    keep: int = Field(ge=0)
    to_account: str | int


class SetSweep(Action):
    type = "set_sweep"
    Params = SetSweepParams

    @classmethod
    def moves(cls, params: BaseModel) -> int:
        return 0  # a standing rule: nothing moves when it is set

    def _text(self, lang: str) -> str:
        keep = som(self.p.keep, lang)
        target = account_name(self.db, self.business, self.p.to_account, lang)
        return pick(
            lang,
            f"Kartada {keep} qoladi, ortig'i «{target}»ga o'tadi",
            f"На карте остаётся {keep}, остальное уходит на «{target}»",
            f"{keep} stays on the card, the rest goes to “{target}”",
        )

    def title(self, lang: str) -> str:
        target = account_name(self.db, self.business, self.p.to_account, lang)
        return pick(
            lang,
            f"Ortiqcha pulni «{target}»ga o'tkazish qoidasi",
            f"Правило: переводить излишек на «{target}»",
            f"Rule: move spare money to “{target}”",
        )

    def steps(self, lang: str) -> list[str]:
        target = account_name(self.db, self.business, self.p.to_account, lang)
        return [
            pick(
                lang,
                f"«{target}» hisobini tekshiryapman",
                f"Проверяю счёт «{target}»",
                f"Checking the account “{target}”",
            ),
            pick(
                lang,
                f"Qoidani yozyapman: kartada {som(self.p.keep, lang)} qoladi",
                f"Записываю правило: на карте остаётся {som(self.p.keep, lang)}",
                f"Writing the rule: {som(self.p.keep, lang)} stays on the card",
            ),
            pick(lang, "Qoidani yoqyapman", "Включаю правило", "Switching the rule on"),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        target = bank.find(self.db, self.business.id, self.p.to_account)
        if target.kind == "card":
            raise ActionError(
                "Ortiqcha pul kartaning o'ziga o'tkazilmaydi: omonat yoki jamg'armani tanlang",
                "Излишек нельзя переводить на саму карту: выберите вклад или копилку",
                "Spare money cannot go to the card itself: choose a deposit or a pot",
            )
        rule, replaced = bank.set_rule(
            self.db,
            self.business,
            "sweep",
            {"keep": self.p.keep, "to_account": target.id, "to_name": target.name},
        )
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Qoida", "Правило", "Rule"), self._text(lang)),
            line(pick(lang, "Yoqilgan sana", "Включено", "Switched on"), day(bank.today(), lang)),
        ]
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={"type": "remove_rule", "params": {"rule_id": rule.id, "restore": replaced}},
        )


def undo_rule(db: Session, business: Business, params: dict) -> None:
    """Switch the rule off, bring back the one it replaced, and remove a pot opened for it
    if that pot is still empty."""
    bank.remove_rule(db, business, params["rule_id"], params.get("restore", []), announce=False)
    pot_id = params.get("opened_pot")
    if pot_id is not None:
        pot = db.get(BankAccount, pot_id)
        if pot is not None and pot.business_id == business.id and pot.balance == 0:
            db.delete(pot)


# ---------------------------------------------------------------- set_setaside


class SetSetasideParams(BaseModel):
    percent: float = Field(gt=0, le=100)
    pot: str | int
    # So'm a month the rule is expected to put aside; the mandate's limit is compared with it.
    monthly: int = Field(0, ge=0)


class SetSetaside(Action):
    type = "set_setaside"
    Params = SetSetasideParams
    target = ("pot",)

    @classmethod
    def moves(cls, params: BaseModel) -> int:
        return params.monthly

    def _pot(self, lang: str) -> str:
        return account_name(self.db, self.business, self.p.pot, lang)

    def title(self, lang: str) -> str:
        share, pot = percent(self.p.percent, lang), self._pot(lang)
        return pick(
            lang,
            f"Har bir tushumning {share}ini «{pot}»ga ajratish",
            f"Откладывать {share} с каждого поступления в «{pot}»",
            f"Set aside {share} of every receipt in “{pot}”",
        )

    def steps(self, lang: str) -> list[str]:
        share, pot = percent(self.p.percent, lang), self._pot(lang)
        return [
            pick(
                lang,
                f"«{pot}» jamg'armasini tayyorlayapman",
                f"Готовлю копилку «{pot}»",
                f"Getting the pot “{pot}” ready",
            ),
            pick(
                lang,
                f"Qoidani yozyapman: har bir tushumning {share}i",
                f"Записываю правило: {share} с каждого поступления",
                f"Writing the rule: {share} of every receipt",
            ),
            pick(lang, "Qoidani yoqyapman", "Включаю правило", "Switching the rule on"),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        opened = None
        try:
            pot = bank.find(self.db, self.business.id, self.p.pot)
        except BankError:
            if str(self.p.pot).strip().isdigit():
                raise
            # The pot named in the proposal does not exist yet: open it.
            pot = opened = bank.open_pot(self.db, self.business, name=str(self.p.pot))
            self.db.flush()
        if pot.kind == "card":
            raise ActionError(
                "Pul kartaning o'ziga ajratilmaydi: jamg'armani tanlang",
                "Откладывать на саму карту нельзя: выберите копилку",
                "Money cannot be set aside on the card itself: choose a pot",
            )
        rule, replaced = bank.set_rule(
            self.db,
            self.business,
            "setaside",
            {"percent": self.p.percent, "pot": pot.id, "pot_name": pot.name},
        )
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Jamg'arma", "Копилка", "Pot"), known(pot.name, lang)),
            line(
                pick(lang, "Har bir tushumdan", "С каждого поступления", "Of every receipt"),
                percent(self.p.percent, lang),
            ),
        ]
        if self.p.monthly:
            lines.append(
                line(
                    pick(lang, "Oyiga taxminan", "Примерно в месяц", "About, a month"),
                    som(self.p.monthly, lang),
                )
            )
        lines.append(
            line(pick(lang, "Yoqilgan sana", "Включено", "Switched on"), day(bank.today(), lang))
        )
        undo = {"rule_id": rule.id, "restore": replaced}
        if opened is not None:
            undo["opened_pot"] = opened.id
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={"type": "remove_rule", "params": undo},
        )


# ---------------------------------------------------------------- open_pot


class OpenPotParams(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    purpose: str = Field("", max_length=200)


class OpenPot(Action):
    type = "open_pot"
    Params = OpenPotParams
    target = ("name",)

    def title(self, lang: str) -> str:
        return pick(
            lang,
            f"«{self.p.name}» jamg'armasini ochish",
            f"Открыть копилку «{self.p.name}»",
            f"Open the pot “{self.p.name}”",
        )

    def steps(self, lang: str) -> list[str]:
        return [
            pick(
                lang,
                "Bunday jamg'arma yo'qligini tekshiryapman",
                "Проверяю, что такой копилки ещё нет",
                "Checking there is no such pot yet",
            ),
            pick(
                lang,
                f"«{self.p.name}» jamg'armasini ochyapman",
                f"Открываю копилку «{self.p.name}»",
                f"Opening the pot “{self.p.name}”",
            ),
            pick(
                lang,
                "Uni kartangiz yoniga qo'yyapman",
                "Ставлю её рядом с вашей картой",
                "Putting it next to your card",
            ),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        pot = bank.open_pot(self.db, self.business, name=self.p.name, purpose=self.p.purpose)
        self.db.flush()
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Jamg'arma", "Копилка", "Pot"), known(pot.name, lang)),
        ]
        if self.p.purpose.strip():
            lines.append(line(pick(lang, "Maqsad", "Цель", "Purpose"), self.p.purpose.strip()))
        lines.append(
            line(
                pick(lang, "Ochilgan sana", "Дата открытия", "Opened on"), day(pot.opened_on, lang)
            )
        )
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={"type": "close_pot", "params": {"account_id": pot.id}},
        )


def undo_open_pot(db: Session, business: Business, params: dict) -> None:
    """Money put in the pot meanwhile goes back to the card; the pot is removed."""
    pot = bank.find(db, business.id, params["account_id"])
    if pot.balance:
        bank.move(db, business, pot, "card", pot.balance)
    db.delete(pot)
    db.flush()


# ---------------------------------------------------------------- order_card


class OrderCardParams(BaseModel):
    bank: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    rate: float = Field(gt=0, le=30)  # percent of a purchase that comes back


class OrderCard(Action):
    """Order a cashback card. In the practice bank it is a standing note on the card: nothing
    moves, and taking it back removes the order."""

    type = "order_card"
    Params = OrderCardParams
    target = ("bank", "name")

    @classmethod
    def moves(cls, params: BaseModel) -> int:
        return 0

    def _rate(self, lang: str) -> str:
        shown = f"{self.p.rate:g}".replace(".", "," if lang != "en" else ".")
        return f"{shown}%"

    def title(self, lang: str) -> str:
        return pick(
            lang,
            f"«{self.p.name}» keshbek kartasiga buyurtma berish",
            f"Заказать карту с кешбэком «{self.p.name}»",
            f"Order the cashback card “{self.p.name}”",
        )

    def steps(self, lang: str) -> list[str]:
        return [
            pick(
                lang,
                "Bunday karta hali yo'qligini tekshiryapman",
                "Проверяю, что такой карты ещё нет",
                "Checking you do not have this card yet",
            ),
            pick(
                lang,
                f"{self.p.bank}: «{self.p.name}» kartasiga ariza to'ldiryapman",
                f"{self.p.bank}: заполняю заявку на карту «{self.p.name}»",
                f"{self.p.bank}: filling in the request for the “{self.p.name}” card",
            ),
            pick(lang, "Buyurtmani yuboryapman", "Отправляю заказ", "Sending the order"),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        rule, replaced = bank.set_rule(
            self.db,
            self.business,
            "cashback",
            {"bank": self.p.bank, "name": self.p.name, "rate": self.p.rate},
        )
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Karta", "Карта", "Card"), f"{self.p.bank} · {self.p.name}"),
            line(
                pick(lang, "Keshbek", "Кешбэк", "Cashback"),
                pick(
                    lang,
                    f"terminal orqali xaridlardan {self._rate(lang)}",
                    f"{self._rate(lang)} с покупок через терминал",
                    f"{self._rate(lang)} of purchases made through a terminal",
                ),
            ),
            line(
                pick(lang, "Buyurtma sanasi", "Дата заказа", "Ordered on"), day(bank.today(), lang)
            ),
        ]
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={"type": "remove_rule", "params": {"rule_id": rule.id, "restore": replaced}},
        )


# ---------------------------------------------------------------- schedule_payment


class SchedulePaymentParams(BaseModel):
    to: str = Field(min_length=1, max_length=120)
    amount: int = Field(gt=0)
    date: date


class SchedulePayment(Action):
    type = "schedule_payment"
    Params = SchedulePaymentParams
    amount_editable = True
    target = ("to",)

    def title(self, lang: str) -> str:
        amount, when = som(self.p.amount, lang), day(self.p.date, lang)
        return pick(
            lang,
            f"{self.p.to}ga {amount} to'lovini {when}ga rejalashtirish",
            f"Запланировать платёж {amount} для {self.p.to} на {when}",
            f"Schedule a payment of {amount} to {self.p.to} for {when}",
        )

    def steps(self, lang: str) -> list[str]:
        amount, when = som(self.p.amount, lang), day(self.p.date, lang)
        return [
            pick(
                lang,
                "Sana va summani tekshiryapman",
                "Проверяю дату и сумму",
                "Checking the date and the amount",
            ),
            pick(
                lang,
                f"To'lovni rejalashtiryapman: {self.p.to}, {amount}",
                f"Планирую платёж: {self.p.to}, {amount}",
                f"Scheduling the payment: {self.p.to}, {amount}",
            ),
            pick(
                lang,
                f"{when} kuniga belgilab qo'yyapman",
                f"Ставлю его на {when}",
                f"Setting it for {when}",
            ),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        if self.p.date < bank.today():
            raise ActionError(
                "To'lov sanasi o'tib ketgan: bugungi yoki keyingi kunni tanlang",
                "Дата платежа уже прошла: выберите сегодняшний или более поздний день",
                "The payment date has passed: choose today or a later day",
            )
        rule, _ = bank.set_rule(
            self.db,
            self.business,
            "scheduled",
            {"to": self.p.to, "amount": self.p.amount, "date": self.p.date.isoformat()},
        )
        lines = [
            practice_bank_line(lang),
            line(pick(lang, "Kimga", "Кому", "To"), self.p.to),
            line(pick(lang, "Summa", "Сумма", "Amount"), som(self.p.amount, lang)),
            line(
                pick(lang, "To'lov sanasi", "Дата платежа", "Payment date"), day(self.p.date, lang)
            ),
            line(
                pick(lang, "Holati", "Статус", "Status"),
                pick(
                    lang,
                    "Rejalashtirildi: pul hali yechilmadi",
                    "Запланирован: деньги ещё не списаны",
                    "Scheduled: no money has left yet",
                ),
            ),
        ]
        return Outcome(
            receipt={"title": self.title(lang), "lines": lines, "reference": reference},
            undo={"type": "remove_rule", "params": {"rule_id": rule.id, "restore": []}},
        )
