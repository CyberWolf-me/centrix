"""What someone said about their money, as ledger entries: one model call, strict checks here.

"Bugun 2 million 400 mingga sotdim, 600 mingi naqd" or "I lent Sardor 2 million, he pays back
on the 15th" becomes entries the user confirms before anything is saved. The model (the same
provider chain as everywhere) only reads; this module decides:

- every amount must come with `heard`, words copied from what was said, and those words must
  really be in it; an amount without them was not said and the entry is dropped;
- kinds, categories and channels outside our lists are replaced by the safe default;
- amounts must be positive and plausible (so'm);
- a cash part larger than the whole is dropped.

Turning spoken words into digits ("ikki million to'rt yuz ming" -> 2400000) is reading, not
calculating. The one sum made here, the card part of a sale = the whole minus the cash part,
is made in code. A question in what was said is handed back as a question, not answered here.
"""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.agent.extract import ExtractUnavailable, ask_json, clean_transcript
from app.db import Business
from app.events import publish
from app.lang import pick
from app.money.models import Obligation, Txn
from app.plan import fmt

log = logging.getLogger(__name__)

__all__ = ["ExtractUnavailable", "confirm", "read", "say"]

# What an entry can be. Money in or out now, or money owed either way.
MOVES = ("income", "expense")
DEBTS = {
    "lent": "lent",  # I gave someone money, they owe me
    "borrowed": "borrowed",  # I took money, I owe them
    "owed_to_me": "receivable",  # a customer has not paid yet
    "i_owe": "payable",  # I have not paid a supplier yet
}
KINDS = (*MOVES, *DEBTS)
CHANNELS = ("cash", "card", "transfer")
PERSONAL = (
    "groceries", "cafes", "delivery", "transport", "subscriptions", "mobile_internet",
    "utilities", "housing", "health", "education", "clothes", "entertainment", "family",
    "instalments", "loans", "fees", "salary", "rent_income", "other_income", "other",
)  # fmt: skip
BUSINESS = (
    "sales", "supplies", "wages", "rent_paid", "taxes", "equipment", "marketing", "utilities",
    "transport", "fees", "other_income", "other",
)  # fmt: skip
AMOUNT_RANGE = (100, 100_000_000_000)
MAX_ENTRIES = 8
MAX_TEXT = 1200


def _categories(kind: str) -> tuple[str, ...]:
    return BUSINESS if kind == "business" else PERSONAL


def _prompt(kind: str, today: date) -> str:
    who = (
        "the owner of a small business in Uzbekistan dictating their bookkeeping"
        if kind == "business"
        else "a person in Uzbekistan dictating their own money diary"
    )
    return (
        f"You turn what {who} said into ledger entries. They may speak Uzbek, Russian or "
        "English, or mix them; the transcript may have small errors.\n"
        "Reply with ONE JSON object and nothing else:\n"
        '{"entries": [E, ...], "question": Q}\n'
        'E = {"kind": K, "amount": A, "cash_part": A or null, "counterparty": text or '
        'null, "what": text or null, "category": C, "channel": CH or null, "date": D or '
        'null, "due": D or null}\n'
        'A = {"value": <whole number of so\'m>, "heard": "<the words of the transcript the '
        'number is based on, copied exactly>"}\n'
        f"K is one of: {', '.join(KINDS)}.\n"
        "- income: money received now (a sale, a salary, a payment from a customer).\n"
        "- expense: money paid now (a purchase, rent, a supplier, wages).\n"
        "- lent: they gave someone money that will be paid back. borrowed: they took money "
        "they will pay back.\n"
        "- owed_to_me: someone has not paid them yet for goods or work. i_owe: they have not "
        "paid someone yet.\n"
        f"C is one of: {', '.join(_categories(kind))}.\n"
        f"CH is one of: {', '.join(CHANNELS)} (only if they said how it was paid).\n"
        f"D is a date as YYYY-MM-DD. Today is {today.isoformat()} ({today.strftime('%A')}). "
        "'yesterday' is the day before; 'on the 15th' is the next 15th for `due`, the last "
        "15th for `date`. Leave null when no day was said.\n"
        "- cash_part: only when they say that part of the amount was cash ('600 of it in "
        "cash', '600 mingi naqd', 'из них наличкой шестьсот').\n"
        "- counterparty: the person or company named (Sardor, Akmal aka, Korzinka).\n"
        "- what: two or three words on what it was for, in the language they spoke.\n"
        "Q is null, or, when they asked something ('can I pay salaries on Friday?', 'bu oy "
        "qancha sarfladim?'), their question word for word.\n"
        "Rules: only what they actually said. Never guess, estimate, add up, subtract or "
        "default an amount; an entry without a spoken amount is left out. Spoken numbers "
        "become digits: '2 million 400 ming', 'ikki million to'rt yuz ming', 'два "
        "четыреста' (said of millions) -> 2400000; '340 ming' -> 340000; '900 тысяч' -> "
        "900000. Amounts are in so'm; ignore a '$' that speech to text put before a number. "
        "When they name another currency (dollars, USD, доллар, euro), leave that entry "
        "out. 'heard' must be copied word for word from the transcript. No entries and no "
        'question -> {"entries": [], "question": null}.'
    )


def _plain(text: str) -> str:
    """Lower case, letters and digits only, single spaces: to compare a quote with the text."""
    text = str(text).lower().replace("’", "'").replace("‘", "'").replace("ʻ", "'")
    return " ".join(re.sub(r"[^\w']+", " ", text).replace("'", "").split())


def _amount(item, said: str) -> tuple[int, str] | None:
    """A spoken amount that holds: a positive whole number with words that were really said."""
    if not isinstance(item, dict):
        return None
    quote = " ".join(str(item.get("heard") or "").split())
    if not quote or not _plain(quote) or _plain(quote) not in said:
        return None
    value = item.get("value")
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    value = round(value)
    if not AMOUNT_RANGE[0] <= value <= AMOUNT_RANGE[1]:
        return None
    return value, quote


def _day(value, today: date, future: bool) -> date | None:
    try:
        day = date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    span = timedelta(days=366)
    if future:
        return day if today - timedelta(days=1) <= day <= today + span * 3 else None
    return day if today - span <= day <= today else None


def _text(value, limit: int = 80) -> str:
    return " ".join(str(value or "").split())[:limit]


def check(raw: dict, transcript: str, kind: str, today: date) -> tuple[list[dict], str]:
    """The model's answer, kept only where it holds: (entries, question)."""
    said = _plain(transcript)
    entries: list[dict] = []
    items = raw.get("entries")
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict) or item.get("kind") not in KINDS:
            continue
        amount = _amount(item.get("amount"), said)
        if amount is None:
            continue  # no spoken amount, no entry
        entry_kind = item["kind"]
        category = item.get("category")
        if category not in _categories(kind):
            category = "other"
        channel = item.get("channel") if item.get("channel") in CHANNELS else None
        entry = {
            "kind": entry_kind,
            "amount": amount[0],
            "heard": amount[1],
            "counterparty": _text(item.get("counterparty")),
            "what": _text(item.get("what")),
            "category": category,
            "channel": channel,
            "date": (_day(item.get("date"), today, future=False) or today).isoformat(),
            "due": None,
            "cash_part": None,
        }
        if entry_kind in DEBTS:
            due = _day(item.get("due"), today, future=True)
            entry["due"] = due.isoformat() if due else None
        else:
            cash = _amount(item.get("cash_part"), said)
            if cash and cash[0] < amount[0]:
                entry["cash_part"] = cash[0]
        entries.append(entry)
        if len(entries) >= MAX_ENTRIES:
            break
    question = raw.get("question")
    question = _text(question, 300) if isinstance(question, str) else ""
    if question and _plain(question) not in said:
        question = ""  # a question they did not ask
    return entries, question


def read(text: str, kind: str, lang: str, today: date | None = None) -> dict:
    """{transcript, entries, question, say} for what was said. Nothing is saved.

    Raises ExtractUnavailable when no model can read it.
    """
    today = today or date.today()
    text = clean_transcript(text)[:MAX_TEXT]
    if not text:
        return {"transcript": "", "entries": [], "question": "", "say": say([], "", lang)}
    entries, question = check(ask_json(_prompt(kind, today), text), text, kind, today)
    log.info("ledger by voice: %d chars heard, %d entries", len(text), len(entries))
    return {
        "transcript": text,
        "entries": entries,
        "question": question,
        "say": say(entries, question, lang),
    }


# ---------------------------------------------------------------- what Centrix says back

_KIND_WORDS = {
    "income": ("tushum", "приход", "income"),
    "expense": ("xarajat", "расход", "expense"),
    "lent": ("qarz berdingiz", "вы дали в долг", "you lent"),
    "borrowed": ("qarz oldingiz", "вы взяли в долг", "you borrowed"),
    "owed_to_me": ("sizga to'lashlari kerak", "вам должны", "owed to you"),
    "i_owe": ("siz to'lashingiz kerak", "вы должны", "you owe"),
}
_CHANNEL_WORDS = {
    "cash": ("naqd", "наличными", "cash"),
    "card": ("karta orqali", "картой", "by card"),
    "transfer": ("o'tkazma bilan", "переводом", "by transfer"),
}


def describe(entry: dict, lang: str) -> str:
    """One entry in words: 'expense 340 000 so'm, cash, Akmal'."""
    parts = [f"{pick(lang, *_KIND_WORDS[entry['kind']])} {fmt.money(entry['amount'], lang)}"]
    if entry.get("cash_part"):
        cash = fmt.money(entry["cash_part"], lang)
        parts.append(
            pick(lang, f"shundan {cash} naqd", f"из них {cash} наличными", f"{cash} of it cash")
        )
    elif entry.get("channel"):
        parts.append(pick(lang, *_CHANNEL_WORDS[entry["channel"]]))
    if entry.get("counterparty"):
        parts.append(entry["counterparty"])
    if entry.get("due"):
        due = fmt.short_date(entry["due"], lang)
        parts.append(pick(lang, f"muddati {due}", f"срок {due}", f"due {due}"))
    return ", ".join(parts)


def say(entries: list[dict], question: str, lang: str) -> str:
    """Centrix's short confirmation, in the first person, of exactly what it understood."""
    if not entries and not question:
        return pick(
            lang,
            "Summani eshitmadim. Masalan: “Bozorda 340 ming naqd sarfladim”.",
            "Я не расслышал сумму. Например: «Потратил на базаре 340 тысяч наличными».",
            "I didn't catch an amount. For example: “I spent 340 thousand in cash at the bazaar.”",
        )
    if not entries:
        return pick(lang, "Savolingizni tushundim.", "Вопрос понял.", "I got your question.")
    listed = "; ".join(describe(entry, lang) for entry in entries)
    return pick(
        lang,
        f"Shunday tushundim: {listed}. Yozib qo'yaymi?",
        f"Я понял так: {listed}. Записать?",
        f"Here's what I understood: {listed}. Shall I write it down?",
    )


# ---------------------------------------------------------------- saving what was confirmed


def _txn(business: Business, entry: dict, amount: int, channel: str) -> Txn:
    direction = "in" if entry["kind"] == "income" else "out"
    return Txn(
        business_id=business.id,
        date=date.fromisoformat(entry["date"]),
        amount=amount,
        direction=direction,
        counterparty=entry.get("counterparty") or "",
        note=entry.get("what") or "",
        channel=channel,
        source=entry.get("source") or "voice",
        account="cash" if channel == "cash" else "card",
        category=entry.get("category") or "other",
        lane="business" if business.kind == "business" else "personal",
        confidence=1.0,
        raw={"heard": entry.get("heard", "")},
    )


def txn_view(row: Txn) -> dict:
    return {
        "type": "txn",
        "id": row.id,
        "date": row.date.isoformat(),
        "amount": row.amount,
        "direction": row.direction,
        "counterparty": row.counterparty,
        "note": row.note,
        "channel": row.channel,
        "source": row.source,
        "category": row.category,
        "lane": row.lane,
    }


def obligation_view(row: Obligation) -> dict:
    return {
        "type": "obligation",
        "id": row.id,
        "kind": row.kind,
        "counterparty": row.counterparty,
        "amount": row.amount,
        "due": row.due.isoformat() if row.due else None,
        "status": row.status,
        "note": row.note,
    }


def confirm(
    db: Session, business: Business, entries: list[dict], today: date | None = None
) -> list[dict]:
    """Save entries the user confirmed (possibly edited); each is checked again here."""
    today = today or date.today()
    saved: list[dict] = []
    for raw in entries[:MAX_ENTRIES]:
        if not isinstance(raw, dict) or raw.get("kind") not in KINDS:
            continue
        amount = raw.get("amount")
        if isinstance(amount, bool) or not isinstance(amount, int):
            continue
        if not AMOUNT_RANGE[0] <= amount <= AMOUNT_RANGE[1]:
            continue
        entry = {
            "kind": raw["kind"],
            "amount": amount,
            "heard": _text(raw.get("heard"), 200),
            "counterparty": _text(raw.get("counterparty")),
            "what": _text(raw.get("what")),
            "category": raw.get("category")
            if raw.get("category") in _categories(business.kind)
            else "other",
            "channel": raw.get("channel") if raw.get("channel") in CHANNELS else None,
            "date": (_day(raw.get("date"), today, future=False) or today).isoformat(),
            "source": "manual" if raw.get("source") == "manual" else "voice",
        }
        if entry["kind"] in DEBTS:
            due = _day(raw.get("due"), today, future=True)
            row = Obligation(
                business_id=business.id,
                kind=DEBTS[entry["kind"]],
                counterparty=entry["counterparty"],
                amount=amount,
                due=due,
                source="voice",
                note=entry["what"],
            )
            db.add(row)
            db.flush()
            saved.append(obligation_view(row))
            continue
        cash = raw.get("cash_part")
        rows = []
        if isinstance(cash, int) and not isinstance(cash, bool) and 0 < cash < amount:
            rows.append(_txn(business, entry, cash, "cash"))
            rows.append(_txn(business, entry, amount - cash, "card"))
        else:
            rows.append(_txn(business, entry, amount, entry["channel"] or "cash"))
        for row in rows:
            db.add(row)
            db.flush()
            saved.append(txn_view(row))
    for view in saved:
        publish(db, business.id, "ledger.entry_added", {"entry": view})
    db.commit()
    return saved
