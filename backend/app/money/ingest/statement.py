"""Reading a bank statement file (CSV, XLSX, PDF) into plain rows.

Banks and payment apps export differently, so nothing is assumed about the layout: the header
row is found by its column names (uz, ru, en), lines above and below the table are skipped, and
numbers and dates are read tolerantly ("1 250 000,00", "-49 000", "49000.00 UZS"; 20.11.2026,
2026-11-20). When the names are not known, the columns are recognised by what they hold: the
column of dates, the column of sums, a column of Kirim/Chiqim (or приход/расход, in/out).
Amounts become whole so'm (tiyin are rounded, half up). Failed or cancelled payments are left out,
and a newest-first export is turned to oldest-first.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.money.rules import plain


class StatementUnreadable(ValueError):
    """The file could not be read as a statement; the message says what to try instead."""


@dataclass(frozen=True)
class ParsedRow:
    date: date
    amount: int  # positive whole so'm
    direction: str  # in | out
    counterparty: str = ""
    note: str = ""
    balance_after: int | None = None
    channel: str = "card"  # card | cash | transfer
    raw: dict = field(default_factory=dict, compare=False)


# Column names as banks write them, already in plain form (lower case, no punctuation).
_COLUMNS = {
    "date": (
        "sana", "sanasi", "operatsiya sanasi", "to lov sanasi", "дата", "дата операции",
        "дата проводки", "date", "transaction date", "posting date",
    ),
    "amount": (
        "summa", "summasi", "miqdor", "miqdori", "to lov miqdori", "to lov summasi",
        "operatsiya summasi", "tranzaksiya summasi", "сумма", "сумма операции",
        "сумма в валюте счета", "сумма платежа", "сумма транзакции", "amount", "sum",
        "transaction amount", "payment amount",
    ),
    "direction": (
        "tranzaksiya turi", "kirim chiqim", "kirim yoki chiqim", "yo nalish", "тип транзакции",
        "приход расход", "направление", "direction", "debit credit", "credit debit", "dr cr",
        "in out",
    ),
    "credit": (
        "kirim", "kirim summasi", "tushum", "приход", "поступление", "зачисление", "кредит",
        "credit", "deposit", "paid in", "money in",
    ),
    "debit": (
        "chiqim", "chiqim summasi", "xarajat", "расход", "списание", "дебет", "debit",
        "withdrawal", "paid out", "money out",
    ),
    "note": (
        "izoh", "tavsif", "operatsiya tavsifi", "to lov maqsadi", "maqsad", "назначение",
        "назначение платежа", "описание", "детали", "комментарий", "description", "details",
        "note", "purpose", "memo", "to lov tafsilotlari", "tafsilotlar", "to lovga izoh",
        "izohlar", "детали платежа", "комментарий к платежу",
    ),
    "counterparty": (
        "kontragent", "qabul qiluvchi", "oluvchi", "jo natuvchi", "qabul qiluvchi jo natuvchi",
        "контрагент", "получатель", "отправитель", "получатель отправитель", "counterparty",
        "payee", "name",
    ),
    # Where a card payment went; the counterparty when no person is named.
    "merchant": (
        "savdo nuqtasi", "yetkazib beruvchi", "yetkazib beruvchi nomi", "do kon", "торговая точка",
        "мерчант", "поставщик", "наименование поставщика", "merchant", "merchant name", "shop",
    ),
    # The bank's own category ("такси", "общепит"): a hint for sorting, kept in the note.
    "category": ("kategoriya", "toifa", "категория", "category"),
    "status": (
        "holati", "holat", "to lov holati", "operatsiya holati", "статус", "статус операции",
        "статус платежа", "status",
    ),
    "balance": (
        "qoldiq", "qoldiq summasi", "balans", "остаток", "баланс", "остаток после операции",
        "balance", "balance after",
    ),
    "channel": ("turi", "operatsiya turi", "тип", "тип операции", "вид операции", "type"),
}  # fmt: skip
_BY_NAME = {name: key for key, names in _COLUMNS.items() for name in names}

_CHANNELS = (
    ("cash", ("naqd", "налич", "cash", "bankomat", "банкомат", "atm")),
    ("transfer", ("o tkazma", "perevod", "перевод", "transfer", "p2p")),
)

# What a direction cell or a status cell says, in plain form.
_IN = ("kirim", "tushum", "приход", "поступление", "зачисление", "пополнение", "credit", "income",
       "in", "cr")  # fmt: skip
_OUT = ("chiqim", "xarajat", "расход", "списание", "debit", "expense", "out", "dr")
_FAILED = ("bekor", "rad etilgan", "xato", "muvaffaqiyatsiz", "отмен", "отклон", "ошибк",
           "неуспеш", "failed", "declined", "cancel", "rejected", "error")  # fmt: skip

_CURRENCY = re.compile(r"(uzs|so['ʻ’`]?m|сум|sum|сўм)\.?", re.IGNORECASE)
_DATE_DMY = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{2}|\d{4})\b")
_DATE_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})")


def parse_amount(value) -> int | None:
    """Whole so'm from a cell, signed; None when the cell holds no number."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float | Decimal):
        number = Decimal(str(value))
    else:
        text = _CURRENCY.sub("", str(value)).replace(" ", " ").replace(" ", " ").strip()
        negative = text.startswith(("-", "−", "–", "(")) or text.endswith("-")
        digits = re.sub(r"[^0-9.,]", "", text)
        if not re.search(r"\d", digits):
            return None
        last = max(digits.rfind(","), digits.rfind("."))
        # The last separator is a decimal point only when 1-2 digits follow it.
        if last >= 0 and 1 <= len(digits) - last - 1 <= 2:
            whole_part = re.sub(r"[.,]", "", digits[:last])
            digits = f"{whole_part or '0'}.{digits[last + 1 :]}"
        else:
            digits = re.sub(r"[.,]", "", digits)
        try:
            number = Decimal(digits)
        except InvalidOperation:
            return None
        if negative:
            number = -number
    return int(number.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def parse_date(value) -> date | None:
    """A date from a cell: a date object, dd.mm.yyyy (or / -), dd.mm.yy, or ISO."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    try:
        if found := _DATE_ISO.match(text):
            return date(int(found[1]), int(found[2]), int(found[3]))
        if found := _DATE_DMY.match(text):
            year = int(found[3])
            return date(year + 2000 if year < 100 else year, int(found[2]), int(found[1]))
    except ValueError:
        return None
    return None


def _text(value) -> str:
    return " ".join(str(value).split()) if value is not None else ""


def _direction(value) -> str | None:
    """in / out from a direction cell (Kirim, Chiqim, приход, +, -), or None."""
    raw = _text(value)
    if raw in ("+", "-", "−"):
        return "in" if raw == "+" else "out"
    words = plain(raw)
    if not words:
        return None
    first = words.split()[0]
    if first in _IN or any(words.startswith(w) for w in _IN if len(w) > 3):
        return "in"
    if first in _OUT or any(words.startswith(w) for w in _OUT if len(w) > 3):
        return "out"
    return None


def _failed(value) -> bool:
    words = plain(_text(value))
    return any(word in words for word in _FAILED)


def _header(cells: list) -> dict[str, list[int]] | None:
    """Column positions if this row is the table's header (a date column and a money column).

    A key may have several columns (two note columns, say); a row takes the first one filled."""
    found: dict[str, list[int]] = {}
    for index, cell in enumerate(cells):
        name = plain(_text(cell))
        key = _BY_NAME.get(name) or _BY_NAME.get(name.split(" uzs")[0].strip())
        if key:
            found.setdefault(key, []).append(index)
    money = "amount" in found or "credit" in found or "debit" in found
    return found if "date" in found and money else None


# ---------------------------------------------------------------- columns known by their contents

_TIME = re.compile(r"^\d{1,2}:\d{2}(:\d{2})?$")
_MONEY = re.compile(r"^[-+−–(]?\s*\d[\d\s\u00a0\u202f.,]*\)?-?$")


def _is_money(value) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, int | float | Decimal):
        return True
    text = _CURRENCY.sub("", _text(value)).strip()
    return bool(text) and not _TIME.match(text) and bool(_MONEY.match(text))


def _wordy(value) -> bool:
    text = _text(value)
    return bool(re.search(r"[A-Za-zА-Яа-яЁё]{3}", text)) and "*" not in text


def _guess_columns(table: list[list]) -> tuple[int, dict[str, list[int]]] | None:
    """(the first data row, the columns) for a table whose header names are not known:
    a date column, a sum column, and a direction column and text columns if there are any."""
    start = next(
        (i for i, cells in enumerate(table) if any(parse_date(c) for c in (cells or []))), None
    )
    if start is None:
        return None
    sample = [list(cells) for cells in table[start : start + 80] if cells]
    width = max(len(cells) for cells in sample)

    def share(test, index: int) -> float:
        cells = [c[index] if index < len(c) else None for c in sample]
        return sum(1 for c in cells if _text(c) and test(c)) / len(sample)

    dates = [i for i in range(width) if share(parse_date, i) >= 0.6]
    money = [i for i in range(width) if i not in dates and share(_is_money, i) >= 0.6]
    if not dates or not money:
        return None
    columns: dict[str, list[int]] = {"date": [dates[0]], "amount": [money[0]]}
    directions = [i for i in range(width) if share(_direction, i) >= 0.6]
    if directions:
        columns["direction"] = [directions[0]]
    taken = set(dates) | set(money) | set(directions)
    texts = [i for i in range(width) if i not in taken and share(_wordy, i) >= 0.3]
    texts.sort(key=lambda i: -len({_text(c[i]) for c in sample if i < len(c)}))
    if texts:
        columns["counterparty"] = [texts[0]]
    if len(texts) > 1:
        columns["note"] = [texts[1]]
    return start, columns


def _channel(text: str) -> str:
    words = plain(text)
    for channel, hints in _CHANNELS:
        if any(hint in words for hint in hints):
            return channel
    return "card"


def _row(cells: list, columns: dict[str, list[int]]) -> ParsedRow | None:
    def cell(key: str):
        for index in columns.get(key, ()):
            if index < len(cells) and _text(cells[index]):
                return cells[index]
        return None

    def every(key: str) -> list[str]:
        seen: list[str] = []
        for index in columns.get(key, ()):
            text = _text(cells[index]) if index < len(cells) else ""
            if text and text not in seen:
                seen.append(text)
        return seen

    day = parse_date(cell("date"))
    if day is None or _failed(cell("status")):
        return None  # a blank line, a subtotal, the footer, a payment that did not go through
    credit, debit = parse_amount(cell("credit")), parse_amount(cell("debit"))
    signed = parse_amount(cell("amount"))
    said = _direction(cell("direction")) or _direction(cell("channel"))
    if credit:
        amount, direction = abs(credit), "in"
    elif debit:
        amount, direction = abs(debit), "out"
    elif signed:
        amount, direction = abs(signed), said or ("in" if signed > 0 else "out")
    else:
        return None
    notes = every("note")
    note = " · ".join(notes + [c for c in every("category") if c not in notes])
    party = _text(cell("counterparty")) or _text(cell("merchant"))
    kind = "" if _direction(cell("channel")) else _text(cell("channel"))
    return ParsedRow(
        date=day,
        amount=amount,
        direction=direction,
        counterparty=party or note,
        note=note if party else "",
        balance_after=parse_amount(cell("balance")),
        channel=_channel(kind or note),
        raw={"cells": [_text(c) for c in cells]},
    )


def rows_from_table(table: list[list]) -> list[ParsedRow]:
    """The statement rows of a table of cells, oldest first.

    Raises StatementUnreadable when neither the header names nor the contents show a date
    column and a sum column."""
    table = [list(cells or []) for cells in table]
    start, columns = 0, None
    for index, cells in enumerate(table):
        if found := _header(cells):
            start, columns = index + 1, found
            break
    if columns is None and (guessed := _guess_columns(table)):
        start, columns = guessed
    if columns is None:
        raise StatementUnreadable(
            "No table with a date column and an amount column was found. "
            "Export the statement from the bank's app as CSV or Excel and upload that file."
        )
    rows = [row for cells in table[start:] if (row := _row(cells, columns))]
    if len(rows) > 1 and rows[0].date > rows[-1].date:
        rows.reverse()  # the app exported newest first
    return rows


def _csv_table(content: bytes) -> list[list[str]]:
    for encoding in ("utf-8-sig", "cp1251"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise StatementUnreadable("The file is not text: save the statement as CSV (UTF-8).")
    lines = text.splitlines()
    delimiter = max(";\t,|", key=lambda d: sum(line.count(d) for line in lines[:40]))
    return [list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)]


def _xlsx_table(content: bytes) -> list[list]:
    from openpyxl import load_workbook

    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl raises many kinds of error for a broken file
        raise StatementUnreadable("The Excel file could not be opened; export it again.") from exc
    table: list[list] = []
    for sheet in book.worksheets:
        table = [list(row) for row in sheet.iter_rows(values_only=True)]
        if any(_header(row) for row in table) or _guess_columns(table):
            break
    book.close()
    return table


def _pdf_table(content: bytes) -> list[list]:
    import pdfplumber

    table: list[list] = []
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page in pdf.pages:
                for found in page.extract_tables():
                    table.extend(found)
    except Exception as exc:  # pdfminer raises many kinds of error for a broken file
        raise StatementUnreadable(
            "The PDF could not be opened. Export the statement as CSV or Excel instead."
        ) from exc
    if not table:
        raise StatementUnreadable(
            "No table was found in the PDF (it may be a scan). "
            "Export the statement from the bank's app as CSV or Excel and upload that file."
        )
    return table


def parse_statement(filename: str, content: bytes) -> list[ParsedRow]:
    """The rows of a statement file, in the file's order. The type comes from the file name."""
    name = (filename or "").lower()
    if name.endswith((".xlsx", ".xlsm")) or content[:2] == b"PK":
        table = _xlsx_table(content)
    elif name.endswith(".pdf") or content[:5] == b"%PDF-":
        table = _pdf_table(content)
    elif name.endswith(".xls"):
        raise StatementUnreadable("Old Excel files (.xls) are not read: save it as .xlsx or CSV.")
    else:
        table = _csv_table(content)
    rows = rows_from_table(table)
    if not rows:
        raise StatementUnreadable("The table was found, but it has no rows with a date and a sum.")
    return rows
