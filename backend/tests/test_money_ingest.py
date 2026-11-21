"""Reading statements and bank messages, sorting rows, and storing them without doubles."""

import io
from datetime import date

import pytest
from openpyxl import Workbook

from app import db
from app.agent import extract
from app.db import Business
from app.money import ingest, rules
from app.money.categories import classify, classify_with_model
from app.money.ingest.statement import ParsedRow, parse_amount, parse_date, rows_from_table
from app.money.models import Txn


@pytest.fixture
def session():
    db.init_engine("sqlite://")
    with db.session() as s:
        yield s


def workspace(session, kind="personal"):
    business = Business(business_type=kind, kind=kind, language="uz")
    session.add(business)
    session.flush()
    return business


# ---------------------------------------------------------------- rules


def test_figures_carry_their_source_and_refuse_unverified_ones():
    brv = rules.figure("brv")
    assert (brv.value, brv.verified) == (440_000, True)
    assert brv.label == (
        "Bazaviy hisoblash miqdori",
        "Базовая расчётная величина",
        "Base calculation value",
    )
    assert brv.source.startswith("https://")
    assert brv.view("en")["label"] == "Base calculation value"
    assert rules.need("pit_rate") == 12
    assert rules.figure("turnover_tax_small").verified is False
    with pytest.raises(rules.UnverifiedFigure, match="allow_unverified=True"):
        rules.need("turnover_tax_small")
    assert rules.need("turnover_tax_small", allow_unverified=True) == 1
    with pytest.raises(KeyError):
        rules.figure("no_such_figure")


def test_category_list_is_the_fixed_one():
    personal = rules.load_categories().ids("personal")
    assert personal == [
        "salary", "rent_income", "other_income", "transfer_in", "refund", "own_transfer", "groceries",
        "cafes", "delivery",
        "transport", "subscriptions", "mobile_internet", "utilities", "housing", "health",
        "education", "clothes", "entertainment", "family", "instalments", "loans", "cash_out",
        "fees", "other",
    ]  # fmt: skip
    business = rules.load_categories().ids("business")
    assert business[len(personal):] == [
        "sales", "supplies", "wages", "rent_paid", "taxes", "equipment", "marketing",
    ]  # fmt: skip
    assert all(len(c.name) == 3 and c.icon for c in rules.load_categories().categories)


def test_published_products_are_complete_and_never_guessed():
    deposits, loans = rules.load_deposits(), rules.load_loans()
    assert 5 <= len(deposits) and 3 <= len(loans)
    for product in deposits + loans + rules.load_cashback():
        assert product.rate > 0 and product.url.startswith("https://")
        assert product.as_of == date(2026, 11, 21)
        # A rate seen only on the aggregator is never marked as verified.
        assert product.verified == ("depozit.uz" not in product.url)
    assert any(p.flexible and p.verified for p in deposits)


def test_merchant_patterns_match_whole_words_and_the_longest_wins():
    match = rules.load_merchants().match
    assert match("KORZINKA CHILONZOR>TASHKENT").category == "groceries"
    assert match("YANDEX.GO*TRIP 4471").id == "yandex_go"
    assert match("Yandex Plus").id == "yandex_plus"
    assert match("UZUM NASIYA").category == "instalments"
    assert match("Uzum Market").category == "other"
    assert match("Kommunal to'lovlar (Payme)").category == "utilities"  # longer than "payme"
    assert match("TDIU kontrakt to'lovi").category == "education"
    assert match("Positive Technologies") is None  # "itv" is not a whole word here
    assert match("Bon! kafe", "in") is None  # shops are matched on money going out only


# ---------------------------------------------------------------- numbers and dates


@pytest.mark.parametrize(
    "text, value",
    [
        ("1 250 000,00", 1_250_000),
        ("-49 000", -49_000),
        ("49000.00 UZS", 49_000),
        ("1,250,000.00", 1_250_000),
        ("1.250.000", 1_250_000),
        ("49 000,5 so'm", 49_001),
        ("14 500 000 сум", 14_500_000),
        ("(620 000)", -620_000),
        ("−410 000,00", -410_000),
        (129000, 129_000),
        (44900.0, 44_900),
        ("", None),
        (None, None),
        ("Jami", None),
    ],
)
def test_parse_amount(text, value):
    assert parse_amount(text) == value


@pytest.mark.parametrize(
    "text, day",
    [
        ("20.11.2026", date(2026, 11, 20)),
        ("5.9.26", date(2026, 9, 5)),
        ("20/11/2026 14:05", date(2026, 11, 20)),
        ("2026-11-20", date(2026, 11, 20)),
        ("2026-11-20T09:30:00", date(2026, 11, 20)),
        ("31.02.2026", None),
        ("Jami kirim", None),
        ("", None),
    ],
)
def test_parse_date(text, day):
    assert parse_date(text) == day


# ---------------------------------------------------------------- files

ENGLISH = (
    "Date,Description,Amount,Balance\n"
    '2026-11-03,"NETFLIX.COM, Amsterdam",-129000.00,"7,100,000.00"\n'
    "2026-11-05,Salary November,14500000.00,21600000.00\n"
)


def test_csv_with_english_headers_and_a_signed_amount():
    first, second = ingest.parse_statement("export.csv", ENGLISH.encode())
    assert first == ParsedRow(
        date=date(2026, 11, 3), amount=129_000, direction="out",
        counterparty="NETFLIX.COM, Amsterdam", note="", balance_after=7_100_000,
    )  # fmt: skip
    assert (second.direction, second.amount, second.balance_after) == ("in", 14_500_000, 21_600_000)


def test_csv_in_russian_with_debit_and_credit_columns_in_cp1251():
    text = (
        "Выписка по карте;;;;;\n"
        "Дата;Описание;Получатель;Приход;Расход;Остаток\n"
        "05.11.2026;Зарплата;ООО Ориент;14 500 000,00;;20 912 300,00\n"
        "06.11.2026;Перевод;Мама;;1 000 000,00;19 912 300,00\n"
        "Итого;;;14 500 000,00;1 000 000,00;\n"
    )
    salary, mum = ingest.parse_statement("vypiska.csv", text.encode("cp1251"))
    assert (salary.direction, salary.amount, salary.counterparty) == (
        "in",
        14_500_000,
        "ООО Ориент",
    )
    assert (mum.direction, mum.amount, mum.note, mum.channel) == (
        "out", 1_000_000, "Перевод", "transfer",
    )  # fmt: skip


def test_xlsx_with_uzbek_headers_and_typed_cells():
    book = Workbook()
    sheet = book.active
    sheet.append(["Ko'chirma", None, None, None])
    sheet.append(["Sana", "Izoh", "Summa (UZS)", "Qoldiq"])
    sheet.append([date(2026, 11, 8), "Spotify", -44900, 6_500_000])
    sheet.append(["10.11.2026", "ijara", "4 500 000,00", "11 000 000,00"])
    sheet.append(["Jami", None, 4_455_100, None])
    out = io.BytesIO()
    book.save(out)
    spotify, rent = ingest.parse_statement("karta.xlsx", out.getvalue())
    assert (spotify.date, spotify.amount, spotify.direction) == (date(2026, 11, 8), 44_900, "out")
    assert (rent.counterparty, rent.amount, rent.direction) == ("ijara", 4_500_000, "in")
    assert rent.balance_after == 11_000_000


def test_a_table_the_way_a_pdf_gives_it():
    table = [
        ["Дата", "Назначение", "Сумма", "Остаток"],
        ["01.11.2026", "Аренда\nза ноябрь", "-6 000 000,00", "9 389 000,00"],
        [None, None, None, None],
        ["Итого", None, "-6 000 000,00", None],
    ]
    (row,) = rows_from_table(table)
    assert (row.counterparty, row.amount, row.direction) == ("Аренда за ноябрь", 6_000_000, "out")


def test_a_payment_app_export_with_kirim_chiqim_newest_first():
    # The layout of a payments app's history export (made-up rows): unsigned sums, the direction
    # in its own column, the shop in a supplier column, the bank's category, a payment status.
    header = ["To'lov sanasi", "To'lov vaqti", "Tranzaksiya turi", "Yetkazib beruvchi nomi",
              "To'lov miqdori", "Kategoriya", "Qabul qiluvchi / jo'natuvchi", "To'lovga izoh",
              "To'lov holati"]  # fmt: skip
    table = [
        header,
        ["21-11-2026", "10:05:08", "Chiqim", "CITY TAXI OPLATA", 14878, "такси", "",
         "Покупка/Платёж", "To'langan"],
        ["20-11-2026", "18:53:19", "Kirim", "Перевод на карту", 1_000_000, "перевод", "Anvar T.",
         "Зачисление перевода", "To'langan"],
        ["20-11-2026", "15:01:07", "Chiqim", "BURGER HOUSE", 8000, "общепит", "", "",
         "Bekor qilingan"],
        ["19-11-2026", "14:16:30", "Kirim", "CITY TAXI OPLATA", 16878, "такси", "",
         "Возврат покупки", "To'langan"],
    ]  # fmt: skip
    refund, transfer, ride = rows_from_table(table)  # oldest first; the cancelled one left out
    assert (ride.date, ride.amount, ride.direction) == (date(2026, 11, 21), 14_878, "out")
    assert (ride.counterparty, ride.note) == ("CITY TAXI OPLATA", "Покупка/Платёж · такси")
    assert (transfer.counterparty, transfer.direction, transfer.channel) == (
        "Anvar T.",
        "in",
        "transfer",
    )
    assert (refund.direction, refund.amount) == ("in", 16_878)
    assert classify([ride])[0].category == "transport"


def test_columns_are_recognised_by_their_contents_when_the_names_are_unknown():
    table = [
        ["Hisobot", None, None, None],
        ["Kun", "Vaqt", "Yo'l", "Nima", "Qancha"],
        ["01.11.2026", "09:15", "Kirim", "Ish haqi, oktyabr", "9 000 000"],
        ["02.11.2026", "13:40", "Chiqim", "Korzinka", "245 000"],
        ["03.11.2026", "19:02", "Chiqim", "Evos", "68 000"],
    ]
    salary, shop, cafe = rows_from_table(table)
    assert (salary.amount, salary.direction, salary.counterparty) == (
        9_000_000,
        "in",
        "Ish haqi, oktyabr",
    )
    assert (shop.amount, shop.direction, shop.counterparty) == (245_000, "out", "Korzinka")
    assert cafe.date == date(2026, 11, 3)


def test_files_that_are_not_statements_say_what_to_do():
    with pytest.raises(ingest.StatementUnreadable, match="CSV or Excel"):
        ingest.parse_statement("scan.pdf", b"%PDF-1.4 not really a pdf")
    with pytest.raises(ingest.StatementUnreadable, match="date column"):
        ingest.parse_statement("notes.csv", b"hello;world\n1;2\n")
    with pytest.raises(ingest.StatementUnreadable, match="no rows"):
        ingest.parse_statement("empty.csv", b"Date;Amount\n")
    with pytest.raises(ingest.StatementUnreadable):
        ingest.parse_statement("broken.xlsx", b"PK not a workbook")
    assert issubclass(ingest.StatementUnreadable, ValueError)


# ---------------------------------------------------------------- bank messages


def test_sms_lines_in_three_wordings():
    text = """
HUMO *4821: Xarid 49 000.00 UZS KORZINKA CHILONZOR 20.11.26 14:05 Balans: 6 412 300.00 UZS
Пополнение 14 500 000 сум. Карта *4821. Доступно: 20 912 300 сум
Karta *4521 To'lov: 129 000 so'm NETFLIX.COM. Qoldiq: 7 100 000 so'm
Sizning tasdiqlash kodingiz: 482 913
"""
    shop, top_up, netflix = ingest.parse_sms(text, today=date(2026, 11, 21))
    assert (shop.date, shop.amount, shop.direction) == (date(2026, 11, 20), 49_000, "out")
    assert (shop.counterparty, shop.balance_after) == ("KORZINKA CHILONZOR", 6_412_300)
    assert (top_up.date, top_up.amount, top_up.direction) == (date(2026, 11, 21), 14_500_000, "in")
    assert top_up.balance_after == 20_912_300
    assert (netflix.amount, netflix.counterparty, netflix.balance_after) == (
        129_000, "NETFLIX.COM", 7_100_000,
    )  # fmt: skip
    assert ingest.parse_sms("Xarid 49 000 UZS KORZINKA") == []  # no date and no `today`


# ---------------------------------------------------------------- sorting


def parsed(day, amount, direction, counterparty, note=""):
    return ParsedRow(date.fromisoformat(day), amount, direction, counterparty, note)


def test_classify_personal_rows():
    rows = [
        parsed("2026-09-02", 187_400, "out", "KORZINKA CHILONZOR"),
        parsed("2026-09-05", 14_500_000, "in", "Orient Soft MChJ", "Ish haqi, sentabr"),
        parsed("2026-09-10", 4_500_000, "in", "Aziz T.", "ijara"),
        parsed("2026-09-06", 1_000_000, "out", "Onam"),
        parsed("2026-09-07", 300_000, "out", "Jasur Karimov"),
        parsed("2026-09-08", 250_000, "in", "Jasur Karimov"),
        parsed("2026-09-09", 5_000_000, "in", "Delta Group MChJ"),
        parsed("2026-10-09", 5_000_000, "in", "Delta Group MChJ"),
    ]
    result = classify(rows, "personal")
    assert [c.index for c in result] == list(range(8))
    assert [c.category for c in result] == [
        "groceries", "salary", "rent_income", "family", "other", "transfer_in", "salary", "salary",
    ]  # fmt: skip
    assert (result[0].confidence, result[0].merchant, result[0].tax_class) == (
        1.0,
        "korzinka",
        "none",
    )
    assert (result[1].tax_class, result[2].tax_class) == ("salary", "rent")
    unknown = result[4]
    assert (unknown.confidence, unknown.needs_review) == (0.3, True)
    assert result[6].confidence == 0.8  # a company paying the same amount a month apart
    assert all(c.lane == "personal" for c in result)
    assert not any(c.needs_review for i, c in enumerate(result) if i != 4)


def test_classify_business_rows_and_their_lanes():
    rows = [
        parsed("2026-09-01", 1_446_000, "in", "Uzcard terminal", "Savdo tushumi"),
        parsed(
            "2026-09-14", 2_400_000, "in", "Bon! kafe", "Tortlar uchun to'lov, hisob-faktura 31"
        ),
        parsed("2026-09-01", 6_000_000, "out", "Chilonzor Savdo Majmuasi MChJ", "Ijara to'lovi"),
        parsed("2026-09-25", 3_500_000, "out", "Dilnoza Yusupova", "Ish haqi, sentabr"),
        parsed("2026-09-03", 2_900_000, "out", "Oqsaroy Un Savdo MChJ", "Un uchun to'lov"),
        parsed("2026-09-12", 1_100_000, "out", "Hududiy elektr tarmoqlari", "Elektr energiya"),
        parsed("2026-09-04", 3_000_000, "out", "Bankomat", "Naqd pul yechish"),
        parsed("2026-09-15", 440_000, "out", "Davlat soliq qo'mitasi", "Ijtimoiy soliq"),
        parsed("2026-09-16", 90_000, "out", "Korzinka"),
    ]
    result = classify(rows, "business")
    assert [(c.category, c.lane, c.tax_class) for c in result] == [
        ("sales", "business", "business_income"),
        ("sales", "business", "business_income"),
        ("rent_paid", "business", "business_expense"),
        ("wages", "business", "business_expense"),
        ("supplies", "business", "business_expense"),
        ("utilities", "business", "business_expense"),
        ("cash_out", "personal", "none"),
        ("taxes", "business", "business_expense"),
        ("groceries", "personal", "none"),
    ]


def test_the_model_may_only_pick_a_category_for_a_row_we_asked_about(monkeypatch):
    asked = []

    def answer(system, text, max_tokens=900):
        asked.append((system, text))
        return {
            "rows": [
                {"id": 7, "category": "transport", "reason": "avtoturargoh"},
                {"id": "8", "category": "health", "reason": "stomatolog"},  # id sent back as text
                {"id": 9, "category": "gambling", "reason": "not in the list"},
                {"id": 10, "category": "other", "reason": "other is not an answer"},
                {"id": 99, "category": "cafes", "reason": "a row nobody asked about"},
                {"id": 7, "category": "cafes", "reason": "a second answer for one row"},
                {"id": 11, "category": "cafes", "amount": 5},  # no reason
                "nonsense",
            ]
        }

    monkeypatch.setattr(extract, "ask_json", answer)
    unknown = [
        {"id": i, "counterparty": f"Do'kon {i}", "note": "", "direction": "out", "amount": 1000}
        for i in (7, 8, 9, 10, 11)
    ]
    assert classify_with_model(unknown, "uz") == [
        {"id": 7, "category": "transport", "reason": "avtoturargoh"},
        {"id": 8, "category": "health", "reason": "stomatolog"},
    ]
    system, text = asked[0]
    assert "transport" in system and "sales" not in system  # personal list only
    assert "1000" not in text  # amounts are not sent: the model has nothing to calculate with
    assert classify_with_model([], "uz") == []


def test_no_model_configured_means_no_answers(monkeypatch):
    def nobody(system, text, max_tokens=900):
        raise extract.ExtractUnavailable("no model is configured")

    monkeypatch.setattr(extract, "ask_json", nobody)
    assert classify_with_model([{"id": 1, "counterparty": "X", "direction": "out"}], "ru") == []
    monkeypatch.setattr(extract, "ask_json", lambda *a, **k: {"rows": "soon"})
    assert classify_with_model([{"id": 1, "counterparty": "X", "direction": "out"}], "ru") == []


# ---------------------------------------------------------------- storing


def test_store_classifies_marks_series_and_skips_what_is_already_there(session):
    business = workspace(session)
    rows = [
        parsed("2026-09-08", 44_900, "out", "Spotify"),
        parsed("2026-10-08", 44_900, "out", "Spotify"),
        parsed("2026-10-09", 21_000, "out", "Yandex Go"),
        parsed("2026-10-09", 21_000, "out", "Yandex Go"),  # two rides at one price: both real
        parsed("2026-10-10", 77_000, "out", "Noma'lum do'kon"),
    ]
    assert ingest.store(session, business, rows) == {
        "added": 5, "skipped": 0, "from": "2026-09-08", "to": "2026-10-10",
    }  # fmt: skip
    saved = list(session.query(Txn).order_by(Txn.id))
    assert [t.category for t in saved] == [
        "subscriptions",
        "subscriptions",
        "transport",
        "transport",
        "other",
    ]
    assert [t.recurring_key for t in saved] == ["out:spotify", "out:spotify", None, None, None]
    assert (saved[4].needs_review, saved[4].confidence) == (True, 0.3)
    assert {t.source for t in saved} == {"statement"}

    again = rows + [parsed("2026-11-08", 44_900, "out", "Spotify")]
    assert ingest.store(session, business, again)["added"] == 1
    assert ingest.store(session, business, again) == {
        "added": 0, "skipped": 6, "from": "2026-09-08", "to": "2026-11-08",
    }  # fmt: skip
    assert session.query(Txn).count() == 6
    assert session.query(Txn).filter(Txn.recurring_key == "out:spotify").count() == 3

    other = workspace(session)  # another workspace has its own ledger
    assert ingest.store(session, other, rows)["added"] == 5
