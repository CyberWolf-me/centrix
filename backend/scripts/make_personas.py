"""Builds the three sample workspaces (docs/SPEC-money.md, section 8) and their sample statements.

Run ONCE, by hand: `uv run python scripts/make_personas.py`. The result is frozen in
`app/money/personas/` (sardor, shirin, aziza: .json, samples/*.csv, samples/*.xlsx) and is never
rebuilt at run time. A fixed seed makes the output the same on every run.

The rows carry no category: the app sorts them with its own classifier when a persona is loaded.
"""

from __future__ import annotations

import csv
import io
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "app" / "money" / "personas"
SEED = 20261120
START, END = date(2026, 9, 1), date(2026, 11, 20)
MONTHS = ((2026, 9, 30), (2026, 10, 31), (2026, 11, 20))  # year, month, last day with rows
MONTH_UZ = {9: "sentabr", 10: "oktabr", 11: "noyabr"}


def _row(day: date, amount: int, direction: str, counterparty: str, note: str = "",
         channel: str = "card", order: int = 5, **extra) -> dict:  # fmt: skip
    return {
        "date": day,
        "amount": amount,
        "direction": direction,
        "counterparty": counterparty,
        "note": note,
        "channel": channel,
        "_order": order,
        **extra,
    }


def _finish(rows: list[dict], opening: int, rng: random.Random) -> list[dict]:
    """Rows in statement order with a time of day and the running card balance."""
    rows.sort(key=lambda r: (r["date"], r["_order"]))  # stable: money in comes first in a day
    balance = opening
    by_day: dict[date, int] = {}
    for row in rows:
        by_day[row["date"]] = by_day.get(row["date"], 0) + 1
    seen: dict[date, int] = {}
    for row in rows:
        index = seen.get(row["date"], 0)
        seen[row["date"]] = index + 1
        # Times climb through the day so the order in the file is the order of the balance.
        slot = (21 - 8) * 60 // by_day[row["date"]]
        minute = 8 * 60 + index * slot + rng.randrange(max(1, slot))
        row["time"] = f"{minute // 60:02d}:{minute % 60:02d}"
        if row.get("account") == "cash":
            row["balance_after"] = None
            continue
        balance += row["amount"] if row["direction"] == "in" else -row["amount"]
        row["balance_after"] = balance
    for row in rows:
        del row["_order"]
        row["date"] = row["date"].isoformat()
    return rows


def _days(rng: random.Random, year: int, month: int, last: int, count: int) -> list[date]:
    return sorted(date(year, month, rng.randint(1, last)) for _ in range(count))


def _scaled(count: int, last: int) -> int:
    """A monthly count cut down for a month that has rows only up to day `last`."""
    return count if last >= 28 else round(count * last / 30)


# ---------------------------------------------------------------- sardor

SARDOR_OPENING = 9_400_000
SARDOR_MIN_TARGET = 6_412_300  # the lowest the card gets in the last 60 days
SARDOR_MONTHLY = (  # counterparty, amount, day of month, channel, note
    ("Beeline", 70_000, 2, "card", "Mobil aloqa"),
    ("Yandex Plus", 39_000, 3, "card", "Obuna"),
    ("Uzonline", 149_000, 4, "card", "Internet"),
    ("Onam", 1_000_000, 6, "transfer", ""),
    ("Kapitalbank kredit", 1_350_000, 7, "transfer", "Kredit so'ndirish"),
    ("Spotify", 44_900, 8, "card", "Obuna"),
    ("Netflix", 129_000, 14, "card", "Obuna"),
    ("Uzum Nasiya", 620_000, 15, "card", "Muddatli to'lov"),
    ("iTV", 35_000, 17, "card", "Obuna"),
    ("Alif Nasiya", 410_000, 18, "card", "Muddatli to'lov"),
    ("Telegram Premium", 49_000, 19, "card", "Obuna"),
)
SARDOR_UTILITIES = {9: 372_000, 10: 389_500, 11: 384_000}
SARDOR_RENT_DAYS = {9: 10, 10: 9, 11: 11}


def build_sardor() -> dict:
    rng = random.Random(SEED)
    rows: list[dict] = []
    for year, month, last in MONTHS:
        rows.append(
            _row(date(year, month, 5), 14_500_000, "in", "Orient Soft MChJ",
                 f"Ish haqi, {MONTH_UZ[month]}", "transfer", order=0)
        )  # fmt: skip
        rows.append(
            _row(date(year, month, SARDOR_RENT_DAYS[month]), 4_500_000, "in", "Aziz T.",
                 "ijara", "transfer", order=0)
        )  # fmt: skip
        for name, amount, day, channel, note in SARDOR_MONTHLY:
            rows.append(_row(date(year, month, day), amount, "out", name, note, channel))
        rows.append(
            _row(date(year, month, 16), SARDOR_UTILITIES[month], "out",
                 "Kommunal to'lovlar (Payme)", "Gaz, elektr, suv")
        )  # fmt: skip

        for day in _days(rng, year, month, last, _scaled(rng.randint(8, 11), last)):
            shop = rng.choice(("Korzinka Chilonzor", "Makro Novza", "Havas"))
            rows.append(_row(day, rng.randrange(900, 4200) * 100, "out", shop))
        for day in _days(rng, year, month, last, _scaled(rng.randint(10, 14), last)):
            rows.append(_row(day, rng.randrange(140, 460) * 100, "out", "Yandex Go"))
        # Food delivery: about 1.6 mln a month.
        orders = _scaled(14, last)
        weights = [rng.uniform(0.6, 1.4) for _ in range(orders)]
        budget = _scaled(1_600_000, last) + rng.randrange(-40, 41) * 1000
        for day, weight in zip(_days(rng, year, month, last, orders), weights, strict=True):
            amount = round(budget * weight / sum(weights) / 100) * 100
            rows.append(_row(day, amount, "out", rng.choice(("Yandex Eats", "Express24"))))
        cafes = ("Evos", "Safia", "Oqtepa Lavash", "Coffee Boom", "Black Star Burger")
        for day in _days(rng, year, month, last, _scaled(rng.randint(4, 6), last)):
            rows.append(_row(day, rng.randrange(450, 2600) * 100, "out", rng.choice(cafes)))
        for day in _days(rng, year, month, last, rng.randint(1, 2)):
            rows.append(_row(day, rng.randrange(380, 1650) * 100, "out", "Oxymed dorixona"))

    rows.append(_row(date(2026, 9, 12), 9_800_000, "out", "TDIU kontrakt to'lovi",
                     "Kontrakt to'lovi", "transfer"))  # fmt: skip
    rows.append(_row(date(2026, 9, 6), 640_000, "out", "LC Waikiki"))
    jacket = _row(date(2026, 9, 20), 1_200_000, "out", "Terra Pro")
    rows.append(jacket)
    rows.append(_row(date(2026, 10, 17), 524_000, "out", "Koton"))
    rows.append(_row(date(2026, 11, 8), 386_000, "out", "LC Waikiki"))

    # One purchase is sized so that the card's lowest point in the last 60 days is the target.
    balance, lowest = SARDOR_OPENING, None
    for row in sorted(rows, key=lambda r: (r["date"], r["_order"])):
        balance += row["amount"] if row["direction"] == "in" else -row["amount"]
        if row["date"] > END - timedelta(days=60) and (lowest is None or balance < lowest):
            lowest = balance
    jacket["amount"] += lowest - SARDOR_MIN_TARGET
    assert 300_000 <= jacket["amount"] <= 3_000_000, jacket["amount"]

    txns = _finish(rows, SARDOR_OPENING, rng)
    return {
        "id": "sardor",
        "kind": "personal",
        "business_type": "personal",
        "language": "uz",
        "profile": {
            "name": "Sardor",
            "salary_day": 5,
            "goal": {"kind": "car", "amount": 160_000_000, "months": 18},
            "cushion_months": 1.0,
        },
        "period": {"from": START.isoformat(), "to": END.isoformat()},
        "card": "8600 **** **** 4821",
        "opening_balance": SARDOR_OPENING,
        "closing_balance": txns[-1]["balance_after"],
        "obligations": [
            {
                "kind": "instalment",
                "counterparty": "Uzum Nasiya",
                "amount": 4_340_000,
                "monthly": 620_000,
                "months_left": 7,
                "note": "Qolgan to'lovlar: 7 x 620 000",
            },
            {
                "kind": "instalment",
                "counterparty": "Alif Nasiya",
                "amount": 1_640_000,
                "monthly": 410_000,
                "months_left": 4,
                "note": "Qolgan to'lovlar: 4 x 410 000",
            },
            {
                "kind": "loan",
                "counterparty": "Kapitalbank kredit",
                "amount": 18_900_000,
                "monthly": 1_350_000,
                "months_left": 14,
                "note": "Qolgan to'lovlar: 14 x 1 350 000",
            },
        ],
        "transactions": txns,
    }


# ---------------------------------------------------------------- shirin

SHIRIN_OPENING = 7_800_000
SUPPLIERS = (  # counterparty, note, lowest and highest payment (thousands)
    ("Oqsaroy Un Savdo MChJ", "Un uchun to'lov", 2400, 3800),
    ("Sut-Qaymoq Servis MChJ", "Qaymoq va sut mahsulotlari", 2800, 4300),
    ("Qadoq Print MChJ", "Qutilar uchun to'lov", 900, 1700),
)


def build_shirin() -> dict:
    rng = random.Random(SEED + 1)
    rows: list[dict] = []
    day = START
    week = 0
    while day <= END:
        total = rng.randrange(1200, 2601) * 1000  # card receipts of the day: 1.2-2.6 mln
        by_terminal = round(total * rng.uniform(0.6, 0.8) / 1000) * 1000
        rows.append(_row(day, by_terminal, "in", "Uzcard terminal", "Savdo tushumi", order=1))
        rows.append(_row(day, total - by_terminal, "in", "Payme QR", "QR orqali tushum", order=1))
        if day.weekday() == 0:  # each week: 2-3 supplier payments, one cash withdrawal
            for offset in sorted(rng.sample(range(6), rng.randint(2, 3))):
                when = day + timedelta(days=offset)
                name, note, low, high = SUPPLIERS[week % 3] if offset < 2 else rng.choice(SUPPLIERS)
                week += 1
                if when <= END:
                    rows.append(_row(when, rng.randrange(low, high) * 1000, "out", name, note,
                                     "transfer"))  # fmt: skip
            when = day + timedelta(days=rng.randint(3, 5))
            if when <= END:
                rows.append(_row(when, rng.randrange(32, 48) * 100_000, "out",
                                 "Bankomat", "Naqd pul yechish", "cash"))  # fmt: skip
        if day.weekday() == 5:  # Saturday's cash sales, told to the app by voice
            rows.append(_row(day, rng.randrange(600, 1400) * 1000, "in", "Naqd savdo",
                             "Kunlik naqd savdo", "cash", source="voice", account="cash"))  # fmt: skip
        day += timedelta(days=1)

    for year, month, last in MONTHS:
        rows.append(_row(date(year, month, 1), 6_000_000, "out", "Chilonzor Savdo Majmuasi MChJ",
                         f"Ijara to'lovi, {MONTH_UZ[month]}", "transfer"))  # fmt: skip
        rows.append(_row(date(year, month, 12), rng.randrange(1050, 1150) * 1000, "out",
                         "Hududiy elektr tarmoqlari", "Elektr energiya"))  # fmt: skip
        rows.append(_row(date(year, month, 13), rng.randrange(430, 470) * 1000, "out",
                         "Hududgaz", "Tabiiy gaz"))  # fmt: skip
        if last >= 25:
            for person in ("Dilnoza Yusupova", "Malika Rahimova"):
                rows.append(_row(date(year, month, 25), 3_500_000, "out", person,
                                 f"Ish haqi, {MONTH_UZ[month]}", "transfer"))  # fmt: skip
    rows.append(_row(date(2026, 9, 14), 2_400_000, "in", "Bon! kafe",
                     "Tortlar uchun to'lov, hisob-faktura 31", "transfer", order=1))  # fmt: skip
    rows.append(_row(date(2026, 10, 9), 2_900_000, "in", "Bon! kafe",
                     "Tortlar uchun to'lov, hisob-faktura 39", "transfer", order=1))  # fmt: skip
    rows.append(_row(date(2026, 11, 18), 9_600_000, "out", "Texnomart",
                     "Konditer pechi (uskuna)"))  # fmt: skip

    txns = _finish(rows, SHIRIN_OPENING, rng)
    closing = [t["balance_after"] for t in txns if t["balance_after"] is not None][-1]
    return {
        "id": "shirin",
        "kind": "business",
        "business_type": "confectionery",
        "language": "uz",
        "profile": {
            "name": "Shirin Uy",
            "activity": "confectionery",
            "regime": "yatt",
            "staff": 2,
            "district": "Chilonzor",
        },
        "period": {"from": START.isoformat(), "to": END.isoformat()},
        "card": "2020 8000 **** 3107",
        "opening_balance": SHIRIN_OPENING,
        "closing_balance": closing,
        "obligations": [
            {
                "kind": "receivable",
                "counterparty": "Bon! kafe",
                "amount": 3_200_000,
                "due": "2026-11-11",
                "note": "Hisob-faktura 47: tortlar, to'lanmagan",
            },
        ],
        "transactions": txns,
    }


# ---------------------------------------------------------------- aziza

AZIZA_OPENING = 3_500_000
STUDENTS = (  # parent who pays, monthly fee, day of the month it usually comes
    ("Dilshod Rahimov", 800_000, 2),
    ("Nodira Saidova", 800_000, 3),
    ("Jasur Toshmatov", 700_000, 1),
    ("Gulnora Ismoilova", 900_000, 5),
    ("Bekzod Aliyev", 700_000, 4),
    ("Kamola Usmonova", 800_000, 6),
    ("Shoxrux Nazarov", 600_000, 2),
    ("Madina Qodirova", 600_000, 7),
)
LATE = "Kamola Usmonova"  # has not paid for November yet


def build_aziza() -> dict:
    """A self-employed English tutor: fees from her students' parents and a learning centre
    come to the same card she lives on."""
    rng = random.Random(SEED + 2)
    rows: list[dict] = []
    for year, month, last in MONTHS:
        for parent, fee, day in STUDENTS:
            if month == 11 and parent == LATE:
                continue
            when = date(year, month, min(last, day + rng.randint(0, 2)))
            rows.append(_row(when, fee, "in", parent,
                             f"Ingliz tili darslari uchun to'lov, {MONTH_UZ[month]}",
                             "transfer", order=1))  # fmt: skip
        if last >= 28:
            rows.append(_row(date(year, month, 28), rng.randrange(22, 27) * 100_000, "in",
                             "IELTS Pro o'quv markazi MChJ",
                             f"Dars soatlari uchun to'lov, shartnoma 12, {MONTH_UZ[month]}",
                             "transfer", order=1))  # fmt: skip
        # Work: the desk at the coworking, ads for new students, textbooks.
        rows.append(_row(date(year, month, 2), 900_000, "out", "Coworking Hub Yunusobod",
                         f"Ish joyi ijarasi, {MONTH_UZ[month]}", "transfer"))  # fmt: skip
        rows.append(_row(date(year, month, 10), 300_000, "out", "Instagram Ads",
                         "Reklama: yangi o'quvchilar"))  # fmt: skip
        rows.append(_row(date(year, month, 8), 70_000, "out", "Beeline", "Mobil aloqa"))
        rows.append(_row(date(year, month, 9), 149_000, "out", "Uzonline", "Uy interneti"))
        rows.append(_row(date(year, month, 12), rng.randrange(170, 200) * 1000, "out",
                         "Hududiy elektr tarmoqlari", "Elektr energiya"))  # fmt: skip
        rows.append(_row(date(year, month, 6), 1_000_000, "out", "Onam", "Onamga yordam",
                         "transfer"))  # fmt: skip
        # Life: shops, rides, cafés, cash.
        for when in _days(rng, year, month, last, _scaled(6, last)):
            shop = rng.choice(("Korzinka Yunusobod", "Havas", "Makro"))
            rows.append(_row(when, rng.randrange(180, 420) * 1000, "out", shop, "Xarid"))
        for when in _days(rng, year, month, last, _scaled(9, last)):
            rows.append(_row(when, rng.randrange(14, 42) * 1000, "out", "Yandex Go", "Taksi"))
        for when in _days(rng, year, month, last, _scaled(4, last)):
            cafe = rng.choice(("Safia", "Evos", "Coffee Bean Tashkent"))
            rows.append(_row(when, rng.randrange(45, 140) * 1000, "out", cafe, "Xarid"))
        for when in _days(rng, year, month, last, _scaled(2, last)):
            rows.append(_row(when, rng.randrange(2, 5) * 100_000, "out", "Oxymed dorixona",
                             "Xarid"))  # fmt: skip
        rows.append(_row(date(year, month, min(last, 15)), 500_000, "out", "Bankomat",
                         "Naqd pul yechish", "cash"))  # fmt: skip
    rows.append(_row(date(2026, 9, 4), 460_000, "out", "Kitob olami",
                     "Darsliklar: Cambridge English"))  # fmt: skip
    rows.append(_row(date(2026, 10, 21), 380_000, "out", "Kitob olami",
                     "Darsliklar: IELTS tayyorgarlik"))  # fmt: skip

    txns = _finish(rows, AZIZA_OPENING, rng)
    closing = [t["balance_after"] for t in txns if t["balance_after"] is not None][-1]
    return {
        "id": "aziza",
        "kind": "business",
        "business_type": "tutoring",
        "language": "uz",
        "profile": {
            "name": "Aziza Karimova",
            "activity": "tutoring",
            "regime": "self_employed",
            "staff": 0,
            "district": "Yunusobod",
        },
        "period": {"from": START.isoformat(), "to": END.isoformat()},
        "card": "8600 4954 **** 6612",
        "opening_balance": AZIZA_OPENING,
        "closing_balance": closing,
        "obligations": [
            {
                "kind": "receivable",
                "counterparty": LATE,
                "amount": 800_000,
                "due": "2026-11-10",
                "note": "Noyabr oyidagi darslar uchun, to'lanmagan",
            },
        ],
        "transactions": txns,
    }


# ---------------------------------------------------------------- files

BUILDERS = {"sardor": build_sardor, "shirin": build_shirin, "aziza": build_aziza}


def json_bytes(persona: dict) -> bytes:
    return (json.dumps(persona, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _money(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + ",00"


def _dmy(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%d.%m.%Y")


def _statement_rows(persona: dict) -> list[dict]:
    return [t for t in persona["transactions"] if t.get("account") != "cash"]


_TYPE_UZ = {"card": "Xarid", "transfer": "O'tkazma", "cash": "Naqd pul"}
_TYPE_RU = {"card": "Покупка", "transfer": "Перевод", "cash": "Наличные"}


def sardor_table(persona: dict, typed: bool = False) -> list[list]:
    """A personal card statement the way an Uzbek bank's app exports it: Kirim / Chiqim columns."""
    rows = _statement_rows(persona)

    def money(value: int | None):
        return value if typed else (_money(value) if value is not None else "")

    table: list[list] = [
        ["Karta bo'yicha ko'chirma"],
        ["Karta", persona["card"]],
        ["Davr", f"{_dmy(persona['period']['from'])} - {_dmy(persona['period']['to'])}"],
        ["Kirish qoldig'i", money(persona["opening_balance"])],
        [],
        ["Sana", "Vaqt", "Operatsiya turi", "Qabul qiluvchi / Jo'natuvchi", "Izoh",
         "Kirim", "Chiqim", "Qoldiq"],
    ]  # fmt: skip
    for t in rows:
        day = date.fromisoformat(t["date"]) if typed else _dmy(t["date"])
        table.append([
            day, t["time"], "Kirim" if t["direction"] == "in" and t["channel"] == "card"
            else _TYPE_UZ[t["channel"]], t["counterparty"], t["note"],
            money(t["amount"]) if t["direction"] == "in" else None if typed else "",
            money(t["amount"]) if t["direction"] == "out" else None if typed else "",
            money(t["balance_after"]),
        ])  # fmt: skip
    total_in = sum(t["amount"] for t in rows if t["direction"] == "in")
    total_out = sum(t["amount"] for t in rows if t["direction"] == "out")
    table += [
        [],
        ["Jami kirim", "", "", "", "", money(total_in)],
        ["Jami chiqim", "", "", "", "", "", money(total_out)],
        ["Chiqish qoldig'i", "", "", "", "", "", "", money(persona["closing_balance"])],
    ]
    return table


def shirin_table(persona: dict, typed: bool = False) -> list[list]:
    """A business account statement in Russian with one signed amount column."""
    rows = _statement_rows(persona)

    def money(value: int):
        return value if typed else _money(value)

    table: list[list] = [
        ["Выписка по счёту"],
        ["Счёт", persona["card"]],
        ["Период", f"{_dmy(persona['period']['from'])} - {_dmy(persona['period']['to'])}"],
        ["Входящий остаток", money(persona["opening_balance"])],
        [],
        ["Дата операции", "Время", "Тип операции", "Контрагент", "Назначение платежа",
         "Сумма", "Остаток"],
    ]  # fmt: skip
    for t in rows:
        signed = t["amount"] if t["direction"] == "in" else -t["amount"]
        kind = (
            "Эквайринг"
            if t["direction"] == "in" and t["channel"] == "card"
            else _TYPE_RU[t["channel"]]
        )
        table.append([
            date.fromisoformat(t["date"]) if typed else _dmy(t["date"]), t["time"], kind,
            t["counterparty"], t["note"],
            signed if typed else ("-" if signed < 0 else "") + _money(abs(signed)),
            money(t["balance_after"]),
        ])  # fmt: skip
    table += [[], ["Исходящий остаток", "", "", "", "", "", money(persona["closing_balance"])]]
    return table


# Aziza banks like Sardor: a personal card statement from the bank's app.
TABLES = {"sardor": sardor_table, "shirin": shirin_table, "aziza": sardor_table}


def csv_bytes(persona: dict) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerows(TABLES[persona["id"]](persona))
    return b"\xef\xbb\xbf" + out.getvalue().encode("utf-8")  # the BOM lets Excel open it


def xlsx_bytes(persona: dict) -> bytes:
    from openpyxl import Workbook

    book = Workbook()
    sheet = book.active
    sheet.title = "Выписка" if persona["id"] == "shirin" else "Ko'chirma"
    for line in TABLES[persona["id"]](persona, typed=True):
        sheet.append(line)
    for column, width in zip("ABCDEFGH", (14, 8, 16, 34, 38, 16, 16, 16), strict=True):
        sheet.column_dimensions[column].width = width
    for cells in sheet.iter_rows():
        for cell in cells:
            if isinstance(cell.value, date):
                cell.number_format = "DD.MM.YYYY"
            elif isinstance(cell.value, int):
                cell.number_format = "# ##0"
    book.properties.created = book.properties.modified = datetime(2026, 11, 20, 12, 0, 0)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def main() -> None:
    (OUT / "samples").mkdir(parents=True, exist_ok=True)
    for name, build in BUILDERS.items():
        persona = build()
        (OUT / f"{name}.json").write_bytes(json_bytes(persona))
        (OUT / "samples" / f"{name}-statement.csv").write_bytes(csv_bytes(persona))
        (OUT / "samples" / f"{name}-statement.xlsx").write_bytes(xlsx_bytes(persona))
        rows = persona["transactions"]
        print(f"{name}: {len(rows)} rows, closing balance {persona['closing_balance']:,}")


if __name__ == "__main__":
    main()
