"""Actions that only prepare something for the user: a declaration's data pack, a reminder's
text, a loan application. Nothing is sent anywhere, so there is nothing to undo.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.actions.banking import check_offer_amount, find_offer, months_text
from app.actions.base import Action, ActionError, Outcome, day, line, percent, som
from app.bank import service as bank
from app.calc.loan import annuity_payment
from app.config import get_settings
from app.db import InputSet
from app.lang import pick
from app.money.models import Obligation, Txn

# ---------------------------------------------------------------- prepare_declaration

# What a declaration is about: its name, and which ledger rows belong to it (the direction,
# then any of: a tax class, a category, a word in the counterparty or the note).
DECLARATIONS: dict[str, dict] = {
    "rent": {
        "label": ("ijara daromadi", "доход от аренды", "rental income"),
        "direction": "in",
        "tax_class": {"rent"},
        "category": {"rent_income"},
        "words": ("ijara", "аренд", "rent"),
    },
    "tuition_refund": {
        "label": ("o'qish to'lovi", "оплата обучения", "tuition paid"),
        "direction": "out",
        "tax_class": set(),
        "category": {"education"},
        "words": ("kontrakt", "контракт", "tuition"),
    },
    "foreign_income": {
        "label": ("chet eldan daromad", "доход из-за рубежа", "income from abroad"),
        "direction": "in",
        "tax_class": {"foreign_income"},
        "category": set(),
        "words": (),
    },
    "turnover": {
        "label": ("savdo tushumi", "выручка", "sales receipts"),
        "direction": "in",
        "tax_class": {"business_income"},
        "category": {"sales"},
        "words": (),
    },
    "salary": {
        "label": ("ish haqi", "зарплата", "salary"),
        "direction": "in",
        "tax_class": {"salary"},
        "category": {"salary"},
        "words": (),
    },
}
_SAME = {
    "rent_income": "rent",
    "rent_undeclared": "rent",
    "tuition": "tuition_refund",
    "education": "tuition_refund",
    "business_income": "turnover",
    "business": "turnover",
    "sales": "turnover",
}
PACK_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}\.xlsx")


def packs_dir(business_id: str) -> Path:
    return get_settings().packs_dir / business_id


def pack_path(business_id: str, name: str) -> Path | None:
    """The file of a data pack by its name, or None for a name that is not one of ours."""
    if not PACK_NAME.fullmatch(name):
        return None
    folder = packs_dir(business_id).resolve()
    path = (folder / name).resolve()
    return path if path.is_relative_to(folder) and path.is_file() else None


class PrepareDeclarationParams(BaseModel):
    year: int = Field(ge=2000, le=2100)
    kind: str = Field(min_length=1, max_length=40)
    # The ledger rows it concerns, when the proposal already knows them.
    txn_ids: list[int] = []


class PrepareDeclaration(Action):
    type = "prepare_declaration"
    Params = PrepareDeclarationParams
    target = ("year", "kind")

    def _kind(self) -> str:
        kind = self.p.kind.strip().lower()
        return _SAME.get(kind, kind)

    def _label(self, lang: str) -> str:
        known = DECLARATIONS.get(self._kind())
        return pick(lang, *known["label"]) if known else self.p.kind

    def _rows(self) -> list[Txn]:
        """The ledger rows of the year this declaration is about, oldest first."""
        query = select(Txn).where(Txn.business_id == self.business.id).order_by(Txn.date, Txn.id)
        rows = [t for t in self.db.scalars(query) if t.date.year == self.p.year]
        if self.p.txn_ids:
            wanted = set(self.p.txn_ids)
            return [t for t in rows if t.id in wanted]
        known = DECLARATIONS.get(self._kind())
        if known is None:  # any other declaration: every income line that is not a transfer
            return [
                t
                for t in rows
                if t.direction == "in" and t.tax_class != "transfer" and t.source != "bank"
            ]

        def belongs(t: Txn) -> bool:
            text = f"{t.counterparty} {t.note}".lower()
            return t.direction == known["direction"] and (
                t.tax_class in known["tax_class"]
                or t.category in known["category"]
                or any(word in text for word in known["words"])
            )

        return [t for t in rows if belongs(t)]

    def title(self, lang: str) -> str:
        label = self._label(lang)
        return pick(
            lang,
            f"{self.p.year}-yil deklaratsiyasi uchun ma'lumotlar: {label}",
            f"Данные для декларации за {self.p.year} год: {label}",
            f"Data for the {self.p.year} declaration: {label}",
        )

    def steps(self, lang: str) -> list[str]:
        label = self._label(lang)
        return [
            pick(
                lang,
                f"{self.p.year}-yilgi qatorlarni yig'yapman: {label}",
                f"Собираю строки за {self.p.year} год: {label}",
                f"Collecting the {self.p.year} lines: {label}",
            ),
            pick(lang, "Jami summalarni hisoblayapman", "Считаю итоги", "Adding up the totals"),
            pick(
                lang,
                "Jadval faylini yozyapman",
                "Записываю таблицу в файл",
                "Writing the spreadsheet",
            ),
        ]

    def _owner(self) -> str:
        latest = self.db.scalars(
            select(InputSet)
            .where(InputSet.business_id == self.business.id)
            .order_by(InputSet.version.desc())
            .limit(1)
        ).first()
        return str((latest.data or {}).get("name") or "") if latest else ""

    def _write(self, path: Path, rows: list[Txn], lang: str) -> None:
        total = sum(t.amount for t in rows)
        by_month: dict[str, list[int]] = defaultdict(list)
        for t in rows:
            by_month[t.date.strftime("%Y-%m")].append(t.amount)
        bold = Font(bold=True)

        book = Workbook()
        summary = book.active
        summary.title = pick(lang, "Xulosa", "Сводка", "Summary")
        summary.append([self.title(lang)])
        summary["A1"].font = bold
        owner = self._owner()
        if owner:
            summary.append([pick(lang, "Kim uchun", "Для кого", "For"), owner])
        summary.append([pick(lang, "Yil", "Год", "Year"), self.p.year])
        summary.append([pick(lang, "Nima", "Что", "What"), self._label(lang)])
        summary.append([pick(lang, "Qatorlar soni", "Число строк", "Lines"), len(rows)])
        summary.append([pick(lang, "Jami, so'm", "Итого, сум", "Total, UZS"), total])
        summary.append([])
        summary.append(
            [
                pick(lang, "Oy", "Месяц", "Month"),
                pick(lang, "Qatorlar", "Строк", "Lines"),
                pick(lang, "Summa, so'm", "Сумма, сум", "Amount, UZS"),
            ]
        )
        for cell in summary[summary.max_row]:
            cell.font = bold
        for month, amounts in sorted(by_month.items()):
            summary.append([month, len(amounts), sum(amounts)])
        summary.append([])
        summary.append(
            [
                pick(
                    lang,
                    "Centrix tayyorladi. Soliq idorasiga yuborilmagan: uni o'zingiz topshirasiz.",
                    "Подготовил Centrix. В налоговую не отправлено: вы подаёте сами.",
                    "Prepared by Centrix. Not sent to the tax office: you file it yourself.",
                )
            ]
        )
        summary.column_dimensions["A"].width = 34
        summary.column_dimensions["B"].width = 22
        summary.column_dimensions["C"].width = 18

        lines = book.create_sheet(pick(lang, "Qatorlar", "Строки", "Lines"))
        lines.append(
            [
                "№",
                pick(lang, "Sana", "Дата", "Date"),
                pick(lang, "Kimdan / kimga", "От кого / кому", "Counterparty"),
                pick(lang, "Izoh", "Примечание", "Note"),
                pick(lang, "Summa, so'm", "Сумма, сум", "Amount, UZS"),
            ]
        )
        for cell in lines[1]:
            cell.font = bold
        for number, t in enumerate(rows, start=1):
            lines.append([number, t.date.isoformat(), t.counterparty, t.note, t.amount])
        lines.append(["", "", "", pick(lang, "Jami", "Итого", "Total"), total])
        for cell in lines[lines.max_row]:
            cell.font = bold
        for sheet, column in ((lines, "E"), (summary, "B"), (summary, "C")):
            for cell in sheet[column]:
                if isinstance(cell.value, int):
                    cell.number_format = "#,##0"
        for column, width in (("A", 6), ("B", 12), ("C", 34), ("D", 34), ("E", 18)):
            lines.column_dimensions[column].width = width

        path.parent.mkdir(parents=True, exist_ok=True)
        book.save(path)

    def run(self, lang: str, reference: str) -> Outcome:
        rows = self._rows()
        if not rows:
            raise ActionError(
                f"{self.p.year}-yil uchun bunday qatorlar topilmadi: {self._label(lang)}",
                f"За {self.p.year} год таких строк не найдено: {self._label(lang)}",
                f"No such lines were found for {self.p.year}: {self._label(lang)}",
            )
        slug = re.sub(r"[^a-z0-9]+", "-", self._kind()).strip("-") or "pack"
        name = f"{slug}-{self.p.year}-{reference}.xlsx"
        self._write(packs_dir(self.business.id) / name, rows, lang)
        total = sum(t.amount for t in rows)
        lines = [
            line(pick(lang, "Yil", "Год", "Year"), str(self.p.year)),
            line(pick(lang, "Nima", "Что", "What"), self._label(lang)),
            line(pick(lang, "Qatorlar soni", "Число строк", "Lines"), str(len(rows))),
            line(pick(lang, "Jami", "Итого", "Total"), som(total, lang)),
            line(pick(lang, "Fayl", "Файл", "File"), name),
            line(
                pick(lang, "Holati", "Статус", "Status"),
                pick(
                    lang,
                    "Tayyor. Soliq idorasiga yuborilmadi: uni o'zingiz topshirasiz",
                    "Готово. В налоговую не отправлено: вы подаёте сами",
                    "Ready. Not sent to the tax office: you file it yourself",
                ),
            ),
        ]
        return Outcome(
            receipt={
                "title": self.title(lang),
                "lines": lines,
                "reference": reference,
                "download": {
                    "name": name,
                    "path": f"/api/workspaces/{self.business.id}/packs/{name}",
                },
            }
        )


# ---------------------------------------------------------------- send_reminder


def days_text(days: int, lang: str) -> str:
    """'9 kun' / '9 дней' / '9 days', with the right word form."""
    if lang == "ru":
        if days % 10 == 1 and days % 100 != 11:
            word = "день"
        elif days % 10 in (2, 3, 4) and days % 100 not in (12, 13, 14):
            word = "дня"
        else:
            word = "дней"
        return f"{days} {word}"
    if lang == "en":
        return f"{days} day" if days == 1 else f"{days} days"
    return f"{days} kun"


class SendReminderParams(BaseModel):
    obligation_id: int


class SendReminder(Action):
    type = "send_reminder"
    Params = SendReminderParams
    target = ("obligation_id",)

    def _owed(self) -> Obligation | None:
        owed = self.db.get(Obligation, self.p.obligation_id)
        if owed is None or owed.business_id != self.business.id:
            return None
        return owed

    def _overdue(self, owed: Obligation) -> int:
        return max(0, (bank.today() - owed.due).days) if owed.due else 0

    def _who(self, lang: str) -> str:
        owed = self._owed()
        return (
            owed.counterparty
            if owed and owed.counterparty
            else pick(lang, "mijoz", "клиент", "the customer")
        )

    def title(self, lang: str) -> str:
        who = self._who(lang)
        return pick(
            lang,
            f"{who} uchun to'lov eslatmasi",
            f"Напоминание об оплате для {who}",
            f"A payment reminder for {who}",
        )

    def steps(self, lang: str) -> list[str]:
        who = self._who(lang)
        return [
            pick(
                lang,
                f"{who} qancha qarzligini tekshiryapman",
                f"Проверяю, сколько должен {who}",
                f"Checking how much {who} owes",
            ),
            pick(
                lang,
                "Muddat necha kun o'tganini sanayapman",
                "Считаю, на сколько дней просрочена оплата",
                "Counting the days it is overdue",
            ),
            pick(
                lang,
                "Xushmuomala eslatma matnini yozyapman",
                "Пишу вежливый текст напоминания",
                "Writing a polite reminder",
            ),
        ]

    def message(self, owed: Obligation) -> str:
        """The reminder itself, in the workspace's language: polite and in the first person."""
        lang = self.business.language
        amount, overdue = som(owed.amount, lang), self._overdue(owed)
        name = owed.counterparty.strip()
        hello = pick(
            lang,
            f"Assalomu alaykum{', ' + name if name else ''}!",
            f"Здравствуйте{', ' + name if name else ''}!",
            f"Hello{', ' + name if name else ''}!",
        )
        if overdue:
            late = days_text(overdue, lang)
            body = pick(
                lang,
                f"{amount} miqdoridagi to'lov haqida eslatmoqchiman: uning muddati {late} "
                "oldin o'tgan. Yaqin kunlarda to'lab yuborsangiz, juda minnatdor bo'laman.",
                f"Напоминаю об оплате на сумму {amount}: срок оплаты прошёл {late} назад. "
                "Очень прошу оплатить в ближайшие дни.",
                f"I am writing to remind you about the payment of {amount}: it was due {late} "
                "ago. I would be grateful if you could pay it in the next few days.",
            )
        elif owed.due:
            when = day(owed.due, lang)
            body = pick(
                lang,
                f"{amount} miqdoridagi to'lov haqida eslatmoqchiman: to'lov muddati {when}. "
                "O'z vaqtida to'lab yuborsangiz, juda minnatdor bo'laman.",
                f"Напоминаю об оплате на сумму {amount}: срок оплаты {when}. "
                "Очень прошу оплатить вовремя.",
                f"I am writing to remind you about the payment of {amount}: it is due on "
                f"{when}. I would be grateful if you could pay it on time.",
            )
        else:
            body = pick(
                lang,
                f"{amount} miqdoridagi to'lov haqida eslatmoqchiman. Imkoningiz bo'lishi bilan "
                "to'lab yuborsangiz, juda minnatdor bo'laman.",
                f"Напоминаю об оплате на сумму {amount}. Очень прошу оплатить, как только "
                "появится возможность.",
                f"I am writing to remind you about the payment of {amount}. I would be "
                "grateful if you could pay it when you can.",
            )
        thanks = pick(lang, "Oldindan rahmat!", "Заранее спасибо!", "Thank you!")
        return f"{hello} {body} {thanks}"

    def run(self, lang: str, reference: str) -> Outcome:
        owed = self._owed()
        if owed is None:
            raise ActionError(
                "Bu qarz yozuvi topilmadi",
                "Эта запись о долге не найдена",
                "This debt record was not found",
            )
        if owed.kind not in ("receivable", "lent") or owed.status != "open":
            raise ActionError(
                "Eslatma faqat sizga qaytarilishi kerak bo'lgan ochiq qarz uchun yoziladi",
                "Напоминание пишется только по открытому долгу, который должны вам",
                "A reminder is written only for an open debt that is owed to you",
            )
        text = self.message(owed)
        overdue = self._overdue(owed)
        lines = [
            line(pick(lang, "Kimga", "Кому", "To"), owed.counterparty),
            line(pick(lang, "Summa", "Сумма", "Amount"), som(owed.amount, lang)),
        ]
        if owed.due:
            lines.append(
                line(pick(lang, "To'lov muddati", "Срок оплаты", "Due"), day(owed.due, lang))
            )
        if overdue:
            lines.append(
                line(
                    pick(lang, "Muddati o'tgan", "Просрочено", "Overdue"),
                    days_text(overdue, lang),
                )
            )
        lines += [
            line(pick(lang, "Xabar matni", "Текст сообщения", "Message"), text),
            line(
                pick(lang, "Holati", "Статус", "Status"),
                pick(
                    lang,
                    "Qoralama: hech kimga yuborilmadi, uni o'zingiz yuborasiz",
                    "Черновик: никому не отправлено, вы отправляете сами",
                    "Draft: nothing was sent, you send it yourself",
                ),
            ),
        ]
        return Outcome(
            receipt={
                "title": self.title(lang),
                "lines": lines,
                "reference": reference,
                "text": text,
            }
        )


# ---------------------------------------------------------------- loan_application


class LoanApplicationParams(BaseModel):
    offer_id: int
    amount: int = Field(gt=0)
    months: int = Field(gt=0, le=600)


class LoanApplication(Action):
    type = "loan_application"
    Params = LoanApplicationParams
    amount_editable = True

    def _bank(self, lang: str) -> str:
        offer = find_offer(self.db, self.business, self.p.offer_id, "loan")
        return offer.bank if offer else pick(lang, "bank", "банк", "the bank")

    def title(self, lang: str) -> str:
        bank_name, amount = self._bank(lang), som(self.p.amount, lang)
        return pick(
            lang,
            f"{bank_name}ga kredit arizasi qoralamasi: {amount}",
            f"Черновик заявки на кредит в {bank_name}: {amount}",
            f"A draft loan application to {bank_name}: {amount}",
        )

    def steps(self, lang: str) -> list[str]:
        bank_name = self._bank(lang)
        return [
            pick(
                lang,
                f"{bank_name} krediti shartlarini tekshiryapman",
                f"Проверяю условия кредита в {bank_name}",
                f"Checking the terms of the loan at {bank_name}",
            ),
            pick(
                lang,
                "Oylik to'lovni hisoblayapman",
                "Считаю ежемесячный платёж",
                "Working out the monthly payment",
            ),
            pick(
                lang,
                "Ariza qoralamasini to'ldiryapman",
                "Заполняю черновик заявки",
                "Filling in the application draft",
            ),
        ]

    def run(self, lang: str, reference: str) -> Outcome:
        offer = find_offer(self.db, self.business, self.p.offer_id, "loan")
        if offer is None:
            raise ActionError(
                "Bu kredit taklifi topilmadi",
                "Это предложение по кредиту не найдено",
                "This loan offer was not found",
            )
        check_offer_amount(offer, self.p.amount)
        if offer.term_months and self.p.months > offer.term_months:
            raise ActionError(
                f"Bu kreditning eng uzun muddati: {months_text(offer.term_months, 'uz')}",
                f"Самый долгий срок этого кредита: {months_text(offer.term_months, 'ru')}",
                f"The longest term of this loan is {months_text(offer.term_months, 'en')}",
            )
        payment = round(annuity_payment(self.p.amount, offer.rate / 100, self.p.months))
        lines = [
            line(pick(lang, "Bank", "Банк", "Bank"), offer.bank),
            line(pick(lang, "Kredit", "Кредит", "Loan"), offer.name),
            line(pick(lang, "Summa", "Сумма", "Amount"), som(self.p.amount, lang)),
            line(pick(lang, "Muddat", "Срок", "Term"), months_text(self.p.months, lang)),
            line(
                pick(
                    lang,
                    "Yillik stavka (e'lon qilingan eng pasti)",
                    "Ставка в год (минимальная из опубликованных)",
                    "Rate a year (the lowest published)",
                ),
                percent(offer.rate, lang),
            ),
            line(
                pick(lang, "Oylik to'lov", "Ежемесячный платёж", "Monthly payment"),
                som(payment, lang),
            ),
            line(
                pick(lang, "Holati", "Статус", "Status"),
                pick(
                    lang,
                    "Qoralama: bankka yuborilmadi",
                    "Черновик: в банк не отправлено",
                    "Draft: not submitted to the bank",
                ),
            ),
        ]
        return Outcome(receipt={"title": self.title(lang), "lines": lines, "reference": reference})
