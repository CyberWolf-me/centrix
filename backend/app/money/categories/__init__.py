"""Sorting ledger rows into the fixed categories (rules/categories.yaml).

Order: the merchant dictionary (confidence 1.0), then what the counterparty, the note and the
regularity of a payment say (0.5-0.9), and whatever is still unknown becomes `other` with
`needs_review=True` (0.3). `classify_with_model` may then ask the AI about the unknown rows; it
can only pick a category id from the list, and works as a no-op when no model is configured.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise

from app.money.calc.base import Tx, tx
from app.money.rules import load_categories, load_merchants, plain

UNKNOWN_CONFIDENCE = 0.3
MODEL_CONFIDENCE = 0.7


@dataclass(frozen=True)
class Classified:
    """What we decided about one row. `index` is the row's position in the list given."""

    index: int
    category: str
    lane: str  # personal | business
    tax_class: str | None
    confidence: float
    needs_review: bool
    merchant: str | None = None
    reason: str = ""


def _words(*phrases: str) -> re.Pattern:
    return re.compile(" (" + "|".join(plain(p) for p in phrases) + ") ")


_SALARY = _words(
    "ish haqi", "oylik", "maosh", "avans", "зарплата", "заработная плата", "аванс", "salary",
    # the way a bank's statement declines them
    "зарплаты", "зарплату", "заработной платы", "заработную плату", "аванса", "wages", "payroll",
)  # fmt: skip
_RENT = _words(
    "ijara", "ijaraga", "ijarasi", "аренда", "аренду", "аренды", "rent", "kvartira uchun",
    "арендная плата", "арендной платы", "арендную плату", "rental",
)  # fmt: skip
_REFUND = _words("возврат", "возврат покупки", "qaytarish", "qaytarildi", "qaytarilgan",
                 "refund", "refunded", "vozvrat")  # fmt: skip
# One's own money put on the card: a cash-in machine, a top-up from one's own account.
_TOPUP = _words("пополнение", "пополнение счёта", "пополнение счета", "cash in", "cashin",
                "o z kartamdan", "o z hisobimdan", "to ldirish", "hisobni to ldirish",
                "между своими", "own account", "top up", "topup")  # fmt: skip
_COMPANY = _words("mchj", "aj", "xk", "ooo", "ооо", "мчж", "ао", "llc", "ltd", "чп", "yatt",
                  "ип", "якка тартибдаги тадбиркор", "atb", "акб")  # fmt: skip
_FAMILY = _words(
    "onam", "otam", "dadam", "oyim", "ayam", "akam", "ukam", "opam", "singlim", "buvim", "oila",
    "oilaga", "мама", "маме", "папа", "папе", "брат", "брату", "сестра", "сестре", "mama", "papa",
    "ota onam", "родителям", "parents", "mother", "father", "mom", "dad",
)  # fmt: skip
_SALES = _words(
    "terminal", "pos", "qr", "tushum", "tushumi", "savdo", "выручка", "эквайринг", "acquiring",
    "inkassatsiya", "sales", "выручки", "выручку", "терминал", "терминалу", "терминала",
    "uzcard", "humo",
)  # fmt: skip
_CLIENT = _words(
    "uchun to lov", "hisob faktura", "sh f", "shartnoma", "buyurtma", "оплата по", "за товар",
    "счет фактура", "счёт фактура", "договор", "заказ", "invoice", "order",
    # "for something": money paid in to a business for a thing or a service
    "uchun", "avans", "оплата за", "за услуги", "счет фактуре", "счёт фактуре", "договору",
    "накладной", "payment for",
)  # fmt: skip
# The same words on money going out to a company: a supplier paid by invoice.
_INVOICE = _words(
    "uchun to lov", "hisob faktura", "shartnoma", "оплата за", "счет фактуре", "счёт фактуре",
    "счет фактура", "счёт фактура", "договору", "накладной", "invoice",
)  # fmt: skip
_TAXES = _words("soliq", "soliqlar", "налог", "налоги", "dsq", "гни", "byudjet", "бюджет", "tax",
                "налога", "налогов", "налоговый", "ндфл", "ндс", "инпс", "taxes")  # fmt: skip
_EQUIPMENT = _words(
    "uskuna", "uskunalar", "оборудование", "pech", "печь", "mikser", "миксер", "muzlatgich",
    "холодильник", "texnika", "техника", "equipment", "оборудования", "стеллажи", "asbob",
    "obyektiv", "obyektivi", "fotoapparat", "kamera", "noutbuk", "kompyuter", "ноутбук",
    "компьютер",
)  # fmt: skip
_MARKETING = _words("reklama", "реклама", "instagram", "target", "smm", "banner", "marketing",
                    "рекламные", "рекламных", "рекламу", "рекламы", "advertising")  # fmt: skip
_SUPPLIES = _words(
    "xomashyo", "mahsulot", "mahsulotlar", "tovar", "un", "shakar", "qaymoq", "sut", "tuxum",
    "yog", "qadoq", "quti", "qutilar", "yetkazib berish", "сырье", "сырьё", "товар", "товары",
    "поставка", "мука", "сахар", "сливки", "упаковка", "коробки", "supplies", "flour",
    "darslik", "darsliklar", "kitob", "kitoblar", "учебник", "учебники", "книги", "textbooks",
    "материалы", "материалов", "стройматериалы", "запчасти", "ehtiyot qism", "ehtiyot qismlar",
    "goods", "materials", "parts",
)  # fmt: skip


def _regular_senders(rows: list[Tx]) -> set[str]:
    """Counterparties that pay in every month: two payments 25-35 days apart, within 10%."""
    by_party: dict[str, list[Tx]] = defaultdict(list)
    for t in rows:
        if t.direction == "in":
            by_party[plain(t.counterparty)].append(t)
    regular = set()
    for party, items in by_party.items():
        items.sort(key=lambda t: t.date)
        for a, b in pairwise(items):
            close = abs(a.amount - b.amount) <= 0.1 * min(a.amount, b.amount)
            if 25 <= (b.date - a.date).days <= 35 and close:
                regular.add(party)
    return regular


def _guess(t: Tx, kind: str, regular: set[str]) -> tuple[str, float, str] | None:
    """(category, confidence, reason) from the words of the row, or None."""
    party = f" {plain(t.counterparty)} "
    text = f" {plain(t.counterparty)} {plain(t.note)} "
    if t.direction == "in":  # money back and one's own money are not income, in any workspace
        if _REFUND.search(text):
            return "refund", 0.9, "a purchase given back"
        if _TOPUP.search(text):
            return "own_transfer", 0.85, "own money put on the card"
    if kind == "business":
        if t.direction == "in":
            if _SALES.search(text):
                return "sales", 0.9, "sales words"
            if _CLIENT.search(text) or _COMPANY.search(party):
                return "sales", 0.8, "payment from a client"
            return None
        for pattern, category in (
            (_TAXES, "taxes"),
            (_SALARY, "wages"),
            (_RENT, "rent_paid"),
            (_EQUIPMENT, "equipment"),
            (_MARKETING, "marketing"),
            (_SUPPLIES, "supplies"),
        ):
            if pattern.search(text):
                return category, 0.85, f"{category} words"
        if _FAMILY.search(text):
            return "family", 0.8, "family words"
        if _INVOICE.search(text) and _COMPANY.search(party):
            return "supplies", 0.7, "a supplier paid by invoice"
        return None
    if t.direction == "in":
        if _SALARY.search(text):
            return "salary", 0.9, "salary words"
        if _RENT.search(text):
            return "rent_income", 0.9, "rent words"
        if plain(t.counterparty) in regular and _COMPANY.search(party):
            return "salary", 0.8, "a company pays the same amount every month"
        if _COMPANY.search(party):
            return "other_income", 0.6, "paid by a company"
        return "transfer_in", 0.6, "money received from a person"
    if _FAMILY.search(text):
        return "family", 0.8, "family words"
    if _RENT.search(text):
        return "housing", 0.8, "rent words"
    return None


def _lane_and_tax(category: str, kind: str, direction: str) -> tuple[str, str | None]:
    rule = load_categories().by_id()[category]
    if kind != "business":
        return "personal", rule.tax_class
    lane = "business" if rule.business or rule.cost else "personal"
    tax_class = rule.tax_class
    if lane == "business" and tax_class == "none":
        tax_class = "business_expense" if direction == "out" else "none"
    return lane, tax_class


def classify(txns, kind: str = "personal") -> list[Classified]:
    """One Classified per row, in the order given. `kind` is the workspace kind."""
    kind = "business" if kind == "business" else "personal"
    rows = [tx(t) for t in txns]
    merchants = load_merchants()
    allowed = set(load_categories().ids(kind))
    regular = _regular_senders(rows)
    result = []
    for index, t in enumerate(rows):
        merchant = merchants.match(f"{t.counterparty} {t.note}", t.direction)
        # An advertising bill names the network it ran on: that is not a subscription.
        advert = kind == "business" and _MARKETING.search(
            f" {plain(t.counterparty)} {plain(t.note)} "
        )
        if merchant and merchant.category == "subscriptions" and advert:
            merchant = None
        if merchant and merchant.category in allowed:
            category, confidence, reason = merchant.category, 1.0, f"merchant: {merchant.name}"
        else:
            merchant = None
            guess = _guess(t, kind, regular)
            category, confidence, reason = guess or ("other", UNKNOWN_CONFIDENCE, "unknown")
        lane, tax_class = _lane_and_tax(category, kind, t.direction)
        result.append(
            Classified(
                index=index,
                category=category,
                lane=lane,
                tax_class=tax_class,
                confidence=confidence,
                needs_review=confidence <= UNKNOWN_CONFIDENCE,
                merchant=merchant.id if merchant else None,
                reason=reason,
            )
        )
    return result


# ---------------------------------------------------------------- the model, optionally

_PROMPT = """You sort bank statement rows of a {kind} account in Uzbekistan into categories.
You get JSON rows: id, counterparty, note, direction (in/out). For each row choose ONE category
id from this list and nothing else:
{ids}
Answer with JSON only: {{"rows": [{{"id": <row id>, "category": "<id from the list>",
"reason": "<a few words in {language}>"}}]}}. Leave a row out if you cannot tell. Never write
amounts or any other number."""

_LANGUAGE = {"uz": "Uzbek (Latin)", "ru": "Russian", "en": "English"}


def classify_with_model(unknown_rows, lang: str = "uz", kind: str = "personal") -> list[dict]:
    """Ask the model about rows the dictionary did not know: `[{id, category, reason}]`.

    Each row needs an `id`. An answer is kept only if its id is one we asked about and its
    category is in the fixed list; everything else is dropped. Returns [] when no model
    answers, so callers work the same with no model configured.
    """
    import json

    from app.agent.extract import ExtractUnavailable, ask_json

    def field(row, name: str):
        return row.get(name) if isinstance(row, dict) else getattr(row, name, None)

    asked = {
        field(row, "id"): {
            "id": field(row, "id"),
            "counterparty": field(row, "counterparty") or "",
            "note": field(row, "note") or "",
            "direction": field(row, "direction"),
        }
        for row in unknown_rows
        if field(row, "id") is not None
    }
    if not asked:
        return []
    allowed = [c for c in load_categories().ids(kind) if c != "other"]
    system = _PROMPT.format(
        kind="business" if kind == "business" else "personal",
        ids=", ".join(allowed),
        language=_LANGUAGE.get(lang, _LANGUAGE["uz"]),
    )
    try:
        answer = ask_json(
            system,
            json.dumps(list(asked.values()), ensure_ascii=False),
            max_tokens=min(4000, 300 + 45 * len(asked)),
        )
    except ExtractUnavailable:
        return []
    found, seen = [], set()
    by_text = {str(row_id): row_id for row_id in asked}
    rows = answer.get("rows")
    for item in rows if isinstance(rows, list) else []:
        if not isinstance(item, dict):
            continue
        # The model may send a number back as text; the id must still be one we asked about.
        row_id = by_text.get(str(item.get("id")))
        category, reason = item.get("category"), item.get("reason")
        if row_id is None or row_id in seen or category not in allowed:
            continue
        if not isinstance(reason, str) or not reason.strip():
            continue
        seen.add(row_id)
        found.append({"id": row_id, "category": category, "reason": reason.strip()[:160]})
    return found
