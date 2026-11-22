"""Builds statement files the way banks and payment apps really export them, for trying the
upload with (`demo-statements/` in the repository's root).

Run ONCE, by hand, from backend/: `uv run python scripts/make_uploads.py`. A fixed seed makes
the output the same on every run. Every person and company in them is made up.

Three personal ones and three of running businesses, each in another layout:

    personal-payment-app-uz.xlsx    a payment app's history: newest first, the direction in its
                                    own column, a status column with cancelled payments
    personal-bank-card-ru.pdf       a bank's card statement: signed sums, the table's header
                                    again on every page
    personal-bank-card-en.csv       an internet bank's export: commas in the sums
    business-llc-account-ru.xlsx    a company's account statement: a title block, debit and
                                    credit columns, the totals at the foot
    business-sole-trader-uz.csv     a sole trader's account: semicolons, decimal commas
    business-self-employed-uz.xlsx  a self-employed person's card in a payment app

`manifest.json` beside them says how many rows each holds and what they add up to: the tests
read every file and compare (tests/test_demo_statements.py).
"""

from __future__ import annotations

import csv
import io
import json
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "demo-statements"
SEED = 20261122
START, END = date(2026, 9, 1), date(2026, 11, 21)
MONTHS = ((2026, 9, 30), (2026, 10, 31), (2026, 11, 21))  # year, month, last day with rows
MONTH = {
    "uz": {9: "sentabr", 10: "oktabr", 11: "noyabr"},
    "ru": {9: "сентябрь", 10: "октябрь", 11: "ноябрь"},
    "en": {9: "September", 10: "October", 11: "November"},
}


def _row(day: date, amount: int, direction: str, what: str, name: str = "", person: str = "",
         tag: str = "", order: int = 5) -> dict:  # fmt: skip
    return {"day": day, "amount": amount, "direction": direction, "what": what, "name": name,
            "person": person, "tag": tag, "order": order}  # fmt: skip


def _days(rng: random.Random, year: int, month: int, last: int, count: int) -> list[date]:
    count = count if last >= 28 else round(count * last / 30)
    return sorted(date(year, month, rng.randint(1, last)) for _ in range(count))


def _finish(rows: list[dict], opening: int, rng: random.Random) -> list[dict]:
    """Rows oldest first, each with a time of day and the balance after it."""
    rows = [r for r in rows if START <= r["day"] <= END]
    rows.sort(key=lambda r: (r["day"], r["order"]))
    balance, clock, day = opening, 0, None
    for row in rows:
        if row["day"] != day:
            day, clock = row["day"], rng.randint(8 * 60, 10 * 60)
        clock = min(clock + rng.randint(7, 140), 23 * 60 + 50)
        row["time"] = f"{clock // 60:02d}:{clock % 60:02d}:{rng.randint(0, 59):02d}"
        balance += row["amount"] if row["direction"] == "in" else -row["amount"]
        row["balance"] = balance
    return rows


# ---------------------------------------------------------------- three people


def person_rows(rng: random.Random, who: dict) -> list[dict]:
    rows: list[dict] = []
    for year, month, last in MONTHS:
        for day, amount, tag in who["pay"]:
            rows.append(_row(date(year, month, day), amount, "in", "salary", who["employer"],
                             tag=tag, order=0))  # fmt: skip
        for name, amount, day, what, tag in who["monthly"]:
            rows.append(_row(date(year, month, day), amount, "out", what, name, tag=tag))
        for person, amount, day, direction, tag in who.get("people", ()):
            rows.append(_row(date(year, month, day), amount, direction, "transfer", "",
                             person, tag, order=0 if direction == "in" else 5))  # fmt: skip
        for day in _days(rng, year, month, last, rng.randint(9, 12)):
            rows.append(_row(day, rng.randrange(700, 3900) * 100, "out", "purchase",
                             rng.choice(who["shops"]), tag="groceries"))  # fmt: skip
        for day in _days(rng, year, month, last, rng.randint(9, 15)):
            rows.append(_row(day, rng.randrange(120, 480) * 100, "out", "purchase",
                             rng.choice(who["rides"]), tag="taxi"))  # fmt: skip
        for day in _days(rng, year, month, last, rng.randint(5, 9)):
            rows.append(_row(day, rng.randrange(380, 2400) * 100, "out", "purchase",
                             rng.choice(who["cafes"]), tag="cafes"))  # fmt: skip
        for day in _days(rng, year, month, last, rng.randint(4, 10)):
            rows.append(_row(day, rng.randrange(520, 1900) * 100, "out", "purchase",
                             rng.choice(who["delivery"]), tag="delivery"))  # fmt: skip
        for day in _days(rng, year, month, last, rng.randint(1, 3)):
            rows.append(_row(day, rng.randrange(300, 1700) * 100, "out", "purchase",
                             who["pharmacy"], tag="health"))  # fmt: skip
        for day in _days(rng, year, month, last, 1):
            rows.append(_row(day, rng.randrange(8, 31) * 100_000 // 10, "out", "cash"))
    rows.extend(_row(*extra) for extra in who.get("once", ()))
    return _finish(rows, who["opening"], rng)


DILNOZA = {
    "opening": 2_150_000,
    "employer": "ZAMIN TEKSTIL MCHJ",
    "pay": ((10, 9_200_000, ""),),
    "monthly": (
        ("UCELL", 60_000, 2, "service", "mobile"),
        ("YANDEX PLUS", 39_000, 3, "service", "subscription"),
        ("TURON TELECOM", 139_000, 5, "service", "internet"),
        ("NETFLIX.COM", 129_000, 11, "service", "subscription"),
        ("UZUM NASIYA", 540_000, 12, "instalment", "instalment"),
        ("ITV", 35_000, 14, "service", "subscription"),
        ("KOMMUNAL TOLOVLAR", 341_000, 15, "service", "utilities"),
        ("XALQ BANKI KREDIT", 980_000, 16, "loan", "loan"),
    ),
    "people": (("Onam", 800_000, 11, "out", ""), ("Karimov B.", 450_000, 20, "in", "")),
    "shops": ("KORZINKA YUNUSOBOD", "MAKRO MINOR", "HAVAS"),
    "rides": ("YANDEX GO", "MYTAXI"),
    "cafes": ("EVOS", "SAFIA", "MAX WAY", "BELLISSIMO PIZZA"),
    "delivery": ("EXPRESS24", "UZUM TEZKOR"),
    "pharmacy": "OXYMED DORIXONA",
    "once": (
        (date(2026, 9, 8), 7_600_000, "out", "service", "TDPU KONTRAKT TOLOVI", "", "education"),
        (date(2026, 9, 19), 486_000, "out", "purchase", "LC WAIKIKI", "", "clothes"),
        (date(2026, 10, 24), 612_000, "out", "purchase", "KOTON", "", "clothes"),
        (date(2026, 11, 3), 28_400, "in", "refund", "YANDEX GO", "", "taxi"),
        (date(2026, 11, 15), 1_250_000, "out", "purchase", "TEXNOMART", "", "electronics"),
    ),
}
TIMUR = {
    "opening": 11_840_000,
    "employer": "ООО «Texno Servis Group»",
    "pay": ((5, 10_200_000, "salary"), (20, 6_800_000, "advance")),
    "monthly": (
        ("Beeline", 90_000, 1, "service", "mobile"),
        ("Yandex Plus", 39_000, 2, "service", "subscription"),
        ("Spotify", 44_900, 4, "service", "subscription"),
        ("Uzonline", 189_000, 6, "service", "internet"),
        ("Ipoteka", 3_240_000, 7, "loan", "mortgage"),
        ("YouTube Premium", 59_000, 9, "service", "subscription"),
        ("Коммунальные услуги", 468_000, 13, "service", "utilities"),
        ("", 15_000, 28, "fee", "sms"),
    ),
    "people": (
        ("Рустам К.", 3_800_000, 8, "in", "rent"),
        ("Алимова Н.", 1_500_000, 6, "out", ""),
    ),
    "shops": ("KORZINKA SERGELI", "MAKRO CHILONZOR", "CARREFOUR"),
    "rides": ("YANDEX GO", "UNG PETRO"),
    "cafes": ("OQTEPA LAVASH", "KFC", "COFFEE BOOM", "LES AILES"),
    "delivery": ("YANDEX EATS", "EXPRESS24"),
    "pharmacy": "GRAND PHARM",
    "once": (
        (date(2026, 9, 27), 2_340_000, "out", "purchase", "MEDIAPARK", "", "electronics"),
        (date(2026, 10, 11), 890_000, "out", "purchase", "DEFACTO", "", "clothes"),
        (date(2026, 10, 30), 1_180_000, "out", "purchase", "MAGIC CITY", "", "fun"),
    ),
}
JASUR = {
    "opening": 18_300_000,
    "employer": "Silk Road Software LLC",
    "pay": ((3, 21_000_000, ""),),
    "monthly": (
        ("Mobiuz", 80_000, 1, "service", "mobile"),
        ("Netflix", 129_000, 4, "service", "subscription"),
        ("Apple Music", 31_000, 5, "service", "subscription"),
        ("Yandex Plus", 39_000, 6, "service", "subscription"),
        ("Sarkor Telecom internet", 219_000, 8, "service", "internet"),
        ("Kapitalbank auto loan", 2_950_000, 9, "loan", "loan"),
        ("Utilities (Payme)", 512_000, 14, "service", "utilities"),
        ("Fit Zone gym", 450_000, 15, "service", "gym"),
    ),
    "people": (("Parents", 2_000_000, 4, "out", ""),),
    "shops": ("KORZINKA", "MAKRO", "CARREFOUR"),
    "rides": ("YANDEX GO", "UZBEKNEFTEGAZ"),
    "cafes": ("EVOS", "SAFIA", "BLACK STAR BURGER", "COFFEE BOOM"),
    "delivery": ("YANDEX EATS", "UZUM TEZKOR"),
    "pharmacy": "OXYMED",
    "once": (
        (date(2026, 9, 16), 1_640_000, "out", "purchase", "ZARA", "", "clothes"),
        (date(2026, 10, 20), 3_900_000, "out", "purchase", "UZBEKISTAN AIRWAYS", "", "travel"),
        (date(2026, 11, 12), 760_000, "out", "purchase", "TERRA PRO", "", "clothes"),
    ),
}

APP_HEADER = ["To'lov sanasi", "To'lov vaqti", "Tranzaksiya turi", "Yetkazib beruvchi nomi",
              "To'lov miqdori", "Kategoriya", "Qabul qiluvchi / jo'natuvchi", "To'lovga izoh",
              "To'lov holati"]  # fmt: skip
APP_CATEGORY = {
    "groceries": "oziq-ovqat", "taxi": "taksi", "cafes": "kafe va restoran",
    "delivery": "yetkazib berish", "health": "dorixona", "mobile": "aloqa",
    "internet": "internet", "subscription": "obuna", "utilities": "kommunal",
    "instalment": "muddatli to'lov", "loan": "kredit", "education": "ta'lim",
    "clothes": "kiyim", "electronics": "texnika", "equipment": "texnika",
}  # fmt: skip


def app_table(rows: list[dict], owner: str, card: str, notes: dict | None = None) -> list[list]:
    """A payment app's history: a title block, then the rows newest first, the cancelled ones
    among them."""
    notes = notes or {}
    table: list[list] = []
    for index, row in enumerate(rows):
        what, into = row["what"], row["direction"] == "in"
        if what == "transfer":
            supplier = "Kartaga o'tkazma" if into else "Kartadan kartaga o'tkazma"
            note = row["tag"] or ("O'tkazma qabul qilindi" if into else "O'tkazma")
            category = "o'tkazma"
        elif what == "salary":
            supplier, note, category = row["name"], "Ish haqi", "ish haqi"
        elif what == "cash":
            supplier, note, category = "BANKOMAT", "Naqd pul yechish", "naqd pul"
        elif what == "refund":
            supplier, note = row["name"], "Xarid qaytarildi"
            category = APP_CATEGORY.get(row["tag"], "boshqa")
        else:
            supplier = row["name"]
            note = notes.get(row["tag"]) or ("Xarid" if what == "purchase" else "To'lov")
            category = APP_CATEGORY.get(row["tag"], "boshqa")
        cells = [row["day"].strftime("%d-%m-%Y"), row["time"], "Kirim" if into else "Chiqim",
                 supplier, row["amount"], category, row["person"], note, "To'langan"]  # fmt: skip
        table.append(cells)
        if what == "purchase" and index % 53 == 17:  # the same payment, declined a minute before
            table.append([*cells[:8], "Bekor qilingan"])
    table.reverse()
    period = f"Davr: {START.strftime('%d.%m.%Y')} – {END.strftime('%d.%m.%Y')}"
    return [["To'lovlar tarixi"], [owner, None, None, f"Karta: {card}"], [period], [], APP_HEADER,
            *table]  # fmt: skip


def ru_money(amount: int, signed: bool = False) -> str:
    text = f"{abs(amount):,}".replace(",", " ") + ",00"
    return (("+" if amount > 0 else "−") + text) if signed else text


def card_ru_table(rows: list[dict]) -> list[list[str]]:
    table = [["Дата операции", "Описание", "Сумма", "Остаток"]]
    for row in rows:
        what, name, person = row["what"], row["name"], row["person"]
        month = MONTH["ru"][row["day"].month]
        if what == "salary":
            kind = "аванса" if row["tag"] == "advance" else "заработной платы"
            text = f"Зачисление {kind} за {month}, {name}"
        elif what == "transfer" and row["direction"] == "in":
            text = f"Перевод от {person}" + (", аренда квартиры" if row["tag"] == "rent" else "")
        elif what == "transfer":
            text = f"Перевод на карту, {person}"
        elif what == "loan":
            text = "Погашение ипотечного кредита, Ipoteka Bank"
        elif what == "fee":
            text = "Комиссия за SMS-информирование"
        elif what == "cash":
            text = "Снятие наличных, банкомат"
        elif what == "service":
            text = f"Оплата услуг: {name}"
        else:
            text = f"Покупка {name} TASHKENT UZ"
        signed = row["amount"] if row["direction"] == "in" else -row["amount"]
        table.append([row["day"].strftime("%d.%m.%Y"), text, ru_money(signed, True),
                      ru_money(row["balance"])])  # fmt: skip
    return table


def card_en_table(rows: list[dict]) -> list[list[str]]:
    table = [["Date", "Description", "Amount", "Currency", "Balance"]]
    for row in rows:
        what, name, person = row["what"], row["name"], row["person"]
        if what == "salary":
            text = f"Salary, {MONTH['en'][row['day'].month]}: {name}"
        elif what == "transfer":
            text = f"Card transfer {'from' if row['direction'] == 'in' else 'to'} {person}"
        elif what == "loan":
            text = f"Loan repayment: {name}"
        elif what == "cash":
            text = "ATM cash withdrawal"
        elif what == "service":
            text = f"Payment: {name}"
        else:
            text = f"POS purchase {name} TASHKENT UZ"
        signed = row["amount"] if row["direction"] == "in" else -row["amount"]
        table.append([row["day"].isoformat(), text, f"{signed:,.2f}", "UZS",
                      f"{row['balance']:,.2f}"])  # fmt: skip
    return table


# ---------------------------------------------------------------- three businesses


def _pay(day: date, amount: int, direction: str, party: str, purpose: str, order: int = 5):
    return {"day": day, "amount": amount, "direction": direction, "party": party,
            "purpose": purpose, "order": order}  # fmt: skip


def llc_rows(rng: random.Random) -> list[dict]:
    """A building-materials shop, a limited company on the turnover tax."""
    rows: list[dict] = []
    suppliers = (
        ("ООО «Toshkent Sement Savdo»", "Оплата за цемент по договору №14 от 12.01.2026"),
        ("ООО «Metall Profil Servis»", "Оплата за металлопрокат по счёт-фактуре №{n}"),
        ("ООО «Lak-Bo'yoq Trade»", "Оплата за лакокрасочные материалы по счёт-фактуре №{n}"),
        ("ИП Рахимов Б. Т.", "Оплата за крепёж и инструмент по накладной №{n}"),
    )
    buyers = ("ООО «Imkon Qurilish»", "ООО «Yangi Uy Development»", "ЧП «Master Remont»")
    day, number = START, 300
    while day <= END:
        if day.weekday() != 6:
            when = day.strftime("%d.%m.%Y")
            rows.append(_pay(day, rng.randrange(900, 2100) * 1000, "in", "ЕОПЦ Uzcard",
                             f"Зачисление торговой выручки по терминалу за {when}", 1))  # fmt: skip
            rows.append(_pay(day, rng.randrange(350, 900) * 1000, "in", "НМПС Humo",
                             f"Зачисление торговой выручки по терминалу за {when}", 1))  # fmt: skip
        if day.weekday() in (1, 3):
            party, purpose = rng.choice(suppliers)
            number += rng.randint(1, 9)
            rows.append(_pay(day, rng.randrange(2800, 5600) * 1000, "out", party,
                             purpose.format(n=number)))  # fmt: skip
        day += timedelta(days=1)
    for year, month, last in MONTHS:
        name = MONTH["ru"][month]
        rows.append(_pay(date(year, month, 1), 9_000_000, "out", "ООО «Sergeli Savdo Majmuasi»",
                         f"Арендная плата за {name} 2026 г. по договору №7"))  # fmt: skip
        rows.append(_pay(date(year, month, 5), 120_000, "out", "АКБ «Namuna Bank»",
                         "Комиссия за ведение счёта"))  # fmt: skip
        rows.append(_pay(date(year, month, 12), rng.randrange(820, 960) * 1000, "out",
                         "АО «Региональные электрические сети»", "Оплата за электроэнергию"))  # fmt: skip
        rows.append(_pay(date(year, month, 14), 2_750_000, "out", "АКБ «Namuna Bank»",
                         "Погашение кредита по договору №КР-2025/118"))  # fmt: skip
        rows.append(_pay(date(year, month, 14), 870_000, "out", "АКБ «Namuna Bank»",
                         "Уплата процентов по кредиту, договор №КР-2025/118"))  # fmt: skip
        rows.append(_pay(date(year, month, 15), rng.randrange(2600, 3100) * 1000, "out",
                         "Государственный налоговый комитет", f"Налог с оборота за {name}"))  # fmt: skip
        rows.append(_pay(date(year, month, 15), 1_620_000, "out",
                         "Государственный налоговый комитет", f"Социальный налог за {name}"))  # fmt: skip
        rows.append(_pay(date(year, month, 18), 1_200_000, "out", "ИП Юсупов А. Р.",
                         "Рекламные услуги (Telegram, Instagram) по акту"))  # fmt: skip
        for count in range(rng.randint(1, 2)):
            when = date(year, month, min(last, 9 + count * 11 + rng.randint(0, 4)))
            number += rng.randint(2, 9)
            rows.append(_pay(when, rng.randrange(6200, 12800) * 1000, "in", rng.choice(buyers),
                             f"Оплата за строительные материалы по счёт-фактуре №{number}", 1))  # fmt: skip
        if last >= 25:
            for person in ("Каримов Ш. А.", "Назарова Д. Б.", "Юлдашев О. М."):
                rows.append(_pay(date(year, month, 25), 4_500_000, "out", person,
                                 f"Заработная плата за {name}"))  # fmt: skip
    rows.append(_pay(date(2026, 10, 21), 7_480_000, "out", "ООО «Texno Jihoz»",
                     "Оплата за стеллажи и кассовое оборудование по счёт-фактуре №88"))  # fmt: skip
    return rows


def llc_table(rows: list[dict], opening: int) -> list[list]:
    """A company's account statement: debit is money out of the account, credit money in."""
    table: list[list] = [
        ["Выписка по лицевому счёту"],
        ["Клиент:", "ООО «Sharq Qurilish Mollari»", None, None, "ИНН:", "309 412 778"],
        ["Счёт:", "2020 8000 9051 2345 6001", None, None, "Валюта:", "UZS"],
        ["Период:", f"с {START.strftime('%d.%m.%Y')} по {END.strftime('%d.%m.%Y')}"],
        ["Входящий остаток:", ru_money(opening)],
        [],
        ["№ п/п", "Дата", "№ док.", "Контрагент", "ИНН контрагента", "Дебет", "Кредит",
         "Назначение платежа"],
    ]  # fmt: skip
    balance, out, into = opening, 0, 0
    for index, row in enumerate(rows, start=1):
        debit = row["amount"] if row["direction"] == "out" else None
        credit = row["amount"] if row["direction"] == "in" else None
        out, into = out + (debit or 0), into + (credit or 0)
        balance += (credit or 0) - (debit or 0)
        taxpayer = str(200_000_000 + sum(map(ord, row["party"])) * 7919 % 99_999_999)
        table.append([index, row["day"].strftime("%d.%m.%Y"), 1000 + index * 3, row["party"],
                      taxpayer, debit, credit, row["purpose"]])  # fmt: skip
    table.append([])
    table.append(["Итого обороты:", None, None, None, None, out, into, None])
    table.append(["Исходящий остаток:", ru_money(balance)])
    return table


def trader_rows(rng: random.Random) -> list[dict]:
    """A car-repair workshop, a sole trader."""
    rows: list[dict] = []
    suppliers = (
        ("«Avto Ehtiyot Qism» MChJ", "Ehtiyot qismlar uchun to'lov, hisob-faktura {n}"),
        ("«Moy Lyuks» MChJ", "Motor moylari va filtrlar uchun to'lov"),
        ("«Shina Markaz» MChJ", "Shinalar uchun to'lov, hisob-faktura {n}"),
    )
    day, number = START, 40
    while day <= END:
        if day.weekday() != 6:
            rows.append(_pay(day, rng.randrange(600, 1500) * 1000, "in", "Humo terminal",
                             "Xizmat ko'rsatishdan tushum", 1))  # fmt: skip
            rows.append(_pay(day, rng.randrange(250, 700) * 1000, "in", "Click",
                             "QR orqali tushum", 1))  # fmt: skip
        if day.weekday() in (0, 3):
            party, purpose = rng.choice(suppliers)
            number += rng.randint(1, 6)
            rows.append(_pay(day, rng.randrange(1500, 3400) * 1000, "out", party,
                             purpose.format(n=number)))  # fmt: skip
        if day.weekday() == 4:
            rows.append(_pay(day, rng.randrange(15, 30) * 100_000, "out", "Bankomat",
                             "Naqd pul yechish"))  # fmt: skip
        day += timedelta(days=1)
    for year, month, last in MONTHS:
        name = MONTH["uz"][month]
        rows.append(_pay(date(year, month, 2), 5_000_000, "out", "«Yunusobod Avto Markaz» MChJ",
                         f"Ijara to'lovi, {name}"))  # fmt: skip
        rows.append(_pay(date(year, month, 6), 60_000, "out", "«Namuna Bank» ATB",
                         "Hisobga xizmat ko'rsatish uchun komissiya"))  # fmt: skip
        rows.append(_pay(date(year, month, 11), rng.randrange(610, 720) * 1000, "out",
                         "Hududiy elektr tarmoqlari", "Elektr energiya uchun to'lov"))  # fmt: skip
        rows.append(_pay(date(year, month, 15), rng.randrange(1300, 1700) * 1000, "out",
                         "Davlat soliq qo'mitasi", f"Aylanmadan soliq, {name}"))  # fmt: skip
        rows.append(_pay(date(year, month, 15), 412_000, "out", "Davlat soliq qo'mitasi",
                         f"Ijtimoiy soliq, {name}"))  # fmt: skip
        rows.append(_pay(date(year, month, 17), rng.randrange(4200, 8800) * 1000, "in",
                         "«Yo'l Trans Logistik» MChJ",
                         f"Avtomobillarga texnik xizmat, shartnoma 14, {name}", 1))  # fmt: skip
        if last >= 25:
            for person in ("Rustam Ergashev", "Aziz Qodirov"):
                rows.append(_pay(date(year, month, 25), 3_200_000, "out", person,
                                 f"Ish haqi, {name}"))  # fmt: skip
    rows.append(_pay(date(2026, 9, 23), 8_900_000, "out", "«Texno Asbob» MChJ",
                     "Avtomobil ko'targichi (uskuna) uchun to'lov"))  # fmt: skip
    return rows


def trader_table(rows: list[dict], opening: int) -> list[list[str]]:
    table = [["Sana", "Hujjat raqami", "Kontragent", "Kirim", "Chiqim", "Qoldiq", "To'lov maqsadi"]]
    balance = opening
    for index, row in enumerate(rows, start=1):
        into = row["direction"] == "in"
        balance += row["amount"] if into else -row["amount"]
        table.append([row["day"].strftime("%d.%m.%Y"), str(7000 + index * 2), row["party"],
                      ru_money(row["amount"]) if into else "",
                      "" if into else ru_money(row["amount"]),
                      ru_money(balance), row["purpose"]])  # fmt: skip
    return table


MADINA = {
    "opening": 3_600_000,
    "employer": "",
    "pay": (),
    "monthly": (
        ("BEELINE", 70_000, 2, "service", "mobile"),
        ("YANDEX PLUS", 39_000, 3, "service", "subscription"),
        ("UZONLINE", 149_000, 6, "service", "internet"),
        ("KOMMUNAL TOLOVLAR", 298_000, 14, "service", "utilities"),
        ("ALIF NASIYA", 720_000, 17, "instalment", "instalment"),
    ),
    "shops": ("KORZINKA CHILONZOR", "HAVAS"),
    "rides": ("YANDEX GO",),
    "cafes": ("SAFIA", "EVOS"),
    "delivery": ("EXPRESS24",),
    "pharmacy": "OXYMED DORIXONA",
    "once": (
        (date(2026, 10, 6), 6_400_000, "out", "purchase", "TEXNOMART", "", "equipment"),
        (date(2026, 9, 21), 380_000, "out", "purchase", "FOTO PRINT SERVIS", "", "prints"),
        (date(2026, 11, 9), 420_000, "out", "purchase", "FOTO PRINT SERVIS", "", "prints"),
    ),
}
CLIENTS = ("Nilufar A.", "Sherzod M.", "Gulbahor T.", "Otabek R.", "Zarina X.", "Farrux S.",
           "Mohira Y.", "Jahongir P.", "Sevara N.", "Ulug'bek D.")  # fmt: skip
SHOOTS = ("Fotosessiya uchun", "To'y suratlari uchun avans", "To'y suratlari uchun qolgan to'lov",
          "Oilaviy fotosessiya uchun", "Reklama suratlari uchun")  # fmt: skip


def self_employed_rows(rng: random.Random) -> list[dict]:
    """A photographer: what her clients send comes to the card she lives on."""
    who = dict(MADINA)
    fees = []
    for year, month, last in MONTHS:
        for day in _days(rng, year, month, last, rng.randint(9, 12)):
            fees.append((day, rng.choice((600, 800, 900, 1200, 1500, 2500, 3500)) * 1000, "in",
                         "transfer", "", rng.choice(CLIENTS), rng.choice(SHOOTS), 0))  # fmt: skip
    who["once"] = (*who["once"], *fees)
    return person_rows(rng, who)


# ---------------------------------------------------------------- files


def xlsx_bytes(table: list[list], title: str, widths: tuple[int, ...]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter

    book = Workbook()
    sheet = book.active
    sheet.title = title
    for cells in table:
        sheet.append(cells)
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for cells in sheet.iter_rows():
        for cell in cells:
            if isinstance(cell.value, int) and cell.value >= 10_000:
                cell.number_format = "#,##0"
    sheet["A1"].font = Font(bold=True, size=13)
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def csv_bytes(table: list[list[str]], delimiter: str) -> bytes:
    text = io.StringIO()
    csv.writer(text, delimiter=delimiter, lineterminator="\r\n").writerows(table)
    return text.getvalue().encode("utf-8-sig")


PDF_PAGE = """<!doctype html><html lang="ru"><meta charset="utf-8"><style>
@page {{ size: A4; margin: 14mm 12mm }}
body {{ font: 9pt Arial, sans-serif; color: #111 }}
h1 {{ font-size: 14pt; margin: 0 0 4pt }} p {{ margin: 1pt 0 }} .head {{ margin-bottom: 9pt }}
table {{ border-collapse: collapse; width: 100% }}
th, td {{ border: 0.6pt solid #333; padding: 3pt 5pt; text-align: left; vertical-align: top }}
th {{ background: #eee }} td.n, th.n {{ text-align: right; white-space: nowrap }}
thead {{ display: table-header-group }} tr {{ break-inside: avoid }}
</style><div class="head"><h1>Выписка по карте</h1>
<p>АКБ «Namuna Bank» · Клиент: Алимов Тимур Рустамович · Карта: 9860 **** **** 2207</p>
<p>Период: {start} – {end} · Валюта: UZS · Входящий остаток: {opening}</p></div>
<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></html>"""


def pdf_bytes(table: list[list[str]], opening: int) -> bytes:
    """The card statement as a bank prints it: the table's header again on every page."""
    from playwright.sync_api import sync_playwright

    def cells(row: list[str], tag: str) -> str:
        return "".join(
            f'<{tag} class="n">{c}</{tag}>' if i >= 2 else f"<{tag}>{c}</{tag}>"
            for i, c in enumerate(row)
        )

    page_html = PDF_PAGE.format(
        start=START.strftime("%d.%m.%Y"), end=END.strftime("%d.%m.%Y"), opening=ru_money(opening),
        head=cells(table[0], "th"),
        body="".join(f"<tr>{cells(row, 'td')}</tr>" for row in table[1:]),
    )  # fmt: skip
    with sync_playwright() as play:
        browser = play.chromium.launch()
        page = browser.new_page()
        page.set_content(page_html)
        data = page.pdf(format="A4", print_background=True)
        browser.close()
    return data


def _sums(rows: list[dict], skipped: int = 0) -> dict:
    return {
        "rows": len(rows),
        "money_in": sum(r["amount"] for r in rows if r["direction"] == "in"),
        "money_out": sum(r["amount"] for r in rows if r["direction"] == "out"),
        "first": min(r["day"] for r in rows).isoformat(),
        "last": max(r["day"] for r in rows).isoformat(),
        "left_out": skipped,  # cancelled payments in the file that are not money moved
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    made: dict[str, dict] = {}

    def keep(name: str, data: bytes, rows: list[dict], who: dict, skipped: int = 0) -> None:
        (OUT / name).write_bytes(data)
        made[name] = {**who, **_sums(rows, skipped)}
        print(f"{name}: {len(rows)} rows, {len(data):,} bytes")

    app_widths = (13, 11, 14, 30, 14, 18, 26, 30, 16)

    rows = person_rows(random.Random(SEED), DILNOZA)
    table = app_table(rows, "Karimova Dilnoza", "8600 **** **** 7314")
    keep("personal-payment-app-uz.xlsx", xlsx_bytes(table, "Tarix", app_widths), rows,
         {"kind": "personal", "salary": 9_200_000},
         sum(1 for cells in table if cells and cells[-1] == "Bekor qilingan"))  # fmt: skip

    rows = person_rows(random.Random(SEED + 1), TIMUR)
    keep("personal-bank-card-ru.pdf", pdf_bytes(card_ru_table(rows), TIMUR["opening"]), rows,
         {"kind": "personal", "salary": 17_000_000})  # fmt: skip

    rows = person_rows(random.Random(SEED + 2), JASUR)
    keep("personal-bank-card-en.csv", csv_bytes(card_en_table(rows), ","), rows,
         {"kind": "personal", "salary": 21_000_000})  # fmt: skip

    rng = random.Random(SEED + 3)
    rows = sorted(llc_rows(rng), key=lambda r: (r["day"], r["order"]))
    keep("business-llc-account-ru.xlsx",
         xlsx_bytes(llc_table(rows, 38_400_000), "Выписка", (8, 12, 9, 38, 16, 15, 15, 62)), rows,
         {"kind": "business", "regime": "llc"})  # fmt: skip

    rng = random.Random(SEED + 4)
    rows = sorted(trader_rows(rng), key=lambda r: (r["day"], r["order"]))
    keep("business-sole-trader-uz.csv", csv_bytes(trader_table(rows, 12_700_000), ";"), rows,
         {"kind": "business", "regime": "yatt"})  # fmt: skip

    rows = self_employed_rows(random.Random(SEED + 5))
    table = app_table(rows, "Yusupova Madina", "9860 **** **** 5540",
                      {"equipment": "Fotoapparat obyektivi", "prints": "Surat chop etish"})  # fmt: skip
    keep("business-self-employed-uz.xlsx", xlsx_bytes(table, "Tarix", app_widths), rows,
         {"kind": "business", "regime": "self_employed"},
         sum(1 for cells in table if cells and cells[-1] == "Bekor qilingan"))  # fmt: skip

    (OUT / "manifest.json").write_text(
        json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )


if __name__ == "__main__":
    main()
