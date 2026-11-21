"""Reading pasted bank SMS and push lines, best effort: amount, direction, merchant, balance.

Banks word these differently, so a line is read by its words, not by a fixed format:
"HUMO *4821: Xarid 49 000.00 UZS KORZINKA CHILONZOR 20.11.26 14:05 Balans: 6 412 300.00 UZS"
"Пополнение 14 500 000 сум. Карта *4821. Доступно: 20 912 300 сум"
A line with no amount or no direction word is skipped; nothing is guessed.
"""

from __future__ import annotations

import re
from datetime import date

from app.money.ingest.statement import ParsedRow, parse_amount, parse_date

_MONEY = r"(\d[\d  .,]*\d|\d)\s*(?:uzs|so['ʻ’`]?m|сум|sum|сўм)?"
_IN = (
    "popolnenie|пополнение|зачисление|zachislenie|поступление|postuplenie|kirim|tushum|tushdi|"
    "to['ʻ’`]?ldirildi|to['ʻ’`]?ldirish|qabul qilindi|received|credited|refund|возврат"
)
_OUT = (
    "xarid|to['ʻ’`]?lov|to['ʻ’`]?landi|yechildi|yechib olindi|chiqim|o['ʻ’`]?tkazma|"
    "списание|spisanie|оплата|oplata|покупка|pokupka|перевод|perevod|снятие|snyatie|"
    "payment|purchase|withdrawal|paid|debited"
)
_BALANCE = r"balans|balance|qoldiq|остаток|ostatok|доступно|dostupno|mavjud"

_DIRECTION = re.compile(rf"(?<![\w])(?:(?P<in>{_IN})|(?P<out>{_OUT}))(?![\w])", re.IGNORECASE)
_BALANCE_RE = re.compile(rf"(?:{_BALANCE})\w*\s*[:=]?\s*{_MONEY}", re.IGNORECASE)
_AMOUNT_RE = re.compile(_MONEY, re.IGNORECASE)
_DATE_RE = re.compile(r"\b(\d{1,2}[./-]\d{1,2}[./-](?:\d{4}|\d{2})|\d{4}-\d{2}-\d{2})\b")
_TIME_RE = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?\b")
_CARD_RE = re.compile(
    r"(?:humo|uzcard|visa|mastercard|karta|карта|card)?\s*[*•]+\s*\d{4}", re.IGNORECASE
)
_CASH = re.compile(r"bankomat|банкомат|atm|naqd|налич|снятие|snyatie", re.IGNORECASE)
_TRANSFER = re.compile(r"o['ʻ’`]?tkazma|перевод|perevod|p2p|transfer", re.IGNORECASE)


def parse_line(line: str, today: date | None = None) -> ParsedRow | None:
    """One SMS or push line as a row, or None when it is not about a payment."""
    text = " ".join(line.split())
    direction = _DIRECTION.search(text)
    if not direction:
        return None
    balance = None
    rest = text
    if found := _BALANCE_RE.search(text):
        balance = parse_amount(found.group(1))
        rest = text[: found.start()] + " " + text[found.end() :]
    day = today
    if found := _DATE_RE.search(rest):
        day = parse_date(found.group(1)) or today
        rest = rest[: found.start()] + " " + rest[found.end() :]
    rest = _TIME_RE.sub(" ", _CARD_RE.sub(" ", rest))
    # The amount is the first number after the direction word, else the first number at all.
    word = _DIRECTION.search(rest)
    start = word.end() if word else 0
    amount_at = _AMOUNT_RE.search(rest, start) or _AMOUNT_RE.search(rest)
    amount = parse_amount(amount_at.group(1)) if amount_at else None
    if not amount or day is None:
        return None
    merchant = rest[: amount_at.start()] + " " + rest[amount_at.end() :]
    merchant = _DIRECTION.sub(" ", merchant)
    merchant = re.sub(r"[^\w&'’ʻ!.+-]+", " ", merchant)
    merchant = " ".join(w for w in merchant.split() if re.search(r"\w", w)).strip(" .-")
    channel = "cash" if _CASH.search(text) else "transfer" if _TRANSFER.search(text) else "card"
    return ParsedRow(
        date=day,
        amount=abs(amount),
        direction="in" if direction.group("in") else "out",
        counterparty=merchant,
        note="",
        balance_after=balance,
        channel=channel,
        raw={"sms": text},
    )


def parse_sms(text: str, today: date | None = None) -> list[ParsedRow]:
    """Every payment found in pasted SMS/push text, one line each. `today` dates undated lines."""
    rows = []
    for line in text.splitlines():
        if row := parse_line(line, today) if line.strip() else None:
            rows.append(row)
    return rows
