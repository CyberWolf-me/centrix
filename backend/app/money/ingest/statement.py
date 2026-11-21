"""Reading a bank statement file (CSV, XLSX, PDF) into plain rows.

Banks export differently, so nothing is assumed about the layout: the header row is found by its
column names (uz, ru, en), lines above and below the table are skipped, and numbers and dates are
read tolerantly ("1 250 000,00", "-49 000", "49000.00 UZS"; 20.11.2026, 2026-11-20).
Amounts become whole so'm (tiyin are rounded, half up).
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
        "summa", "summasi", "miqdor", "сумма", "сумма операции", "сумма в валюте счета",
        "amount", "sum",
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
        "note", "purpose", "memo",
    ),
    "counterparty": (
        "kontragent", "qabul qiluvchi", "oluvchi", "jo natuvchi", "qabul qiluvchi jo natuvchi",
        "savdo nuqtasi", "контрагент", "получатель", "отправитель", "получатель отправитель",
        "торговая точка", "мерчант", "counterparty", "merchant", "payee", "name",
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


def _header(cells: list) -> dict[str, int] | None:
    """Column positions if this row is the table's header (a date column and a money column)."""
    found: dict[str, int] = {}
    for index, cell in enumerate(cells):
        name = plain(_text(cell))
        key = _BY_NAME.get(name) or _BY_NAME.get(name.split(" uzs")[0].strip())
        if key and key not in found:
            found[key] = index
    money = "amount" in found or "credit" in found or "debit" in found
    return found if "date" in found and money else None


def _channel(text: str) -> str:
    words = plain(text)
    for channel, hints in _CHANNELS:
        if any(hint in words for hint in hints):
            return channel
    return "card"


def rows_from_table(table: list[list]) -> list[ParsedRow]:
    """The statement rows of a table of cells. Raises StatementUnreadable without a header."""
    columns = None
    rows: list[ParsedRow] = []
    for cells in table:
        cells = list(cells or [])
        if columns is None:
            columns = _header(cells)
            continue

        found = {key: cells[index] for key, index in columns.items() if index < len(cells)}
        cell = found.get
        day = parse_date(cell("date"))
        if day is None:
            continue  # a blank line, a subtotal, the footer
        credit, debit = parse_amount(cell("credit")), parse_amount(cell("debit"))
        signed = parse_amount(cell("amount"))
        if credit:
            amount, direction = abs(credit), "in"
        elif debit:
            amount, direction = abs(debit), "out"
        elif signed:
            amount, direction = abs(signed), "in" if signed > 0 else "out"
        else:
            continue
        note, party = _text(cell("note")), _text(cell("counterparty"))
        kind = _text(cell("channel"))
        rows.append(
            ParsedRow(
                date=day,
                amount=amount,
                direction=direction,
                counterparty=party or note,
                note=note if party else "",
                balance_after=parse_amount(cell("balance")),
                channel=_channel(kind or note),
                raw={"cells": [_text(c) for c in cells]},
            )
        )
    if columns is None:
        raise StatementUnreadable(
            "No table with a date column and an amount column was found. "
            "Export the statement from the bank's app as CSV or Excel and upload that file."
        )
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
        if any(_header(row) for row in table):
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
