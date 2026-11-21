"""The number checker: reading numbers in Uzbek and Russian text, and rejecting invented ones."""

import pytest

from app.plan.checker import Allowed, check_text, extract_numbers


def values(text):
    return [(round(n.values[0], 6), n.percent) for n in extract_numbers(text)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Oylik to'lov 7 846 571 so'm", [(7_846_571, False)]),
        ("Oylik to'lov 7 846 571 so'm", [(7_846_571, False)]),
        ("Платёж 7,85 млн сум", [(7_850_000, False)]),
        ("foyda 30.72 mln so'm", [(30_720_000, False)]),
        ("Chegara 5,28 mlrd so'm", [(5_280_000_000, False)]),
        ("ijara 800 ming so'm", [(800_000, False)]),
        ("stavka 24%", [(24, True)]),
        ("stavka 24 foiz", [(24, True)]),
        ("ulushi 42,9 %", [(42.9, True)]),
        ("kuniga 42,7 mijoz", [(42.7, False)]),
        ("1,296,000 so'm", [(1_296_000, False)]),
        ("1.296.000 so'm", [(1_296_000, False)]),
        ("zarar -5 949 071 so'm", [(5_949_071, False)]),
    ],
)
def test_reads_numbers(text, expected):
    assert values(text) == expected


def test_a_range_shares_its_unit():
    assert values("stavka 24–28%") == [(24, True), (28, True)]
    assert values("maosh 5-7 mln so'm") == [(5_000_000, False), (7_000_000, False)]


def test_one_separator_and_three_digits_is_ambiguous():
    (n,) = extract_numbers("7,846 so'm")
    assert n.values == pytest.approx([7.846, 7846])


@pytest.mark.parametrize(
    "text",
    [
        "2026-yil 1-iyundan boshlab",
        "с 1 июня 2026 года",
        "17.11.2026 holatiga",
        "2026-06-01",
        "PF-100 farmoni, УП-100, ZRU-787, № 100",
        "Soliq kodeksining 461-moddasi",
        "статья 461 Налогового кодекса",
        "har oy 15-sanagacha, 1-chorak",
        "ежемесячно до 15-го числа",
        "https://lex.uz/docs/8237115 va lex.uz/ru/docs/4674893",
        "soat 09:00 da",
        "1. Birinchi qadam\n2. Ikkinchi qadam\n## 3. Sarlavha",
    ],
)
def test_dates_references_and_links_are_not_numbers(text):
    assert extract_numbers(text) == []


ALLOWED = Allowed(
    plain=[7_846_571, 30_720_000, 200_000_000, 42.7, 52.2, 80, 36, 11.4, 5_280_000_000, 3.92],
    percent=[24, 42.9, 4, 12],
)


@pytest.mark.parametrize(
    "text",
    [
        "Oylik to'lov 7 846 571 so'm, kredit 200 000 000 so'm, muddati 36 oy.",
        "Oylik to'lov taxminan 7,85 mln so'm.",
        "Oylik to'lov taxminan 7,8 mln so'm.",  # fair rounding to one decimal
        "Oylik to'lov qariyb 8 mln so'm.",
        "Oylik to'lov qariyb 8 000 000 so'm.",  # a round figure written in full
        "Kutilgan foyda 30,72 mln so'm, ya'ni 30,7 mln.",
        "Zararsizlik nuqtasi kuniga 42,7 mijoz, kredit bilan 52,2; kutilgani 80.",
        "Zararsizlik nuqtasi kuniga taxminan 43 mijoz.",
        "Yillik 24% stavka, o'z mablag'i 42,9%.",
        "Chegara 5,28 mlrd so'm (2026-yil 1-iyundan, PF-100).",
        "Foyda to'lovdan 3,92 baravar ko'p.",
        "Rejada 3 ta ssenariy va 12 bo'lim bor.",  # small counts are not checked
        "Xarajatlar 11 oyda qoplanadi.",  # 11.4 rounded
        "Stavka 4 dan 12% gacha.",  # a number without a unit may be a percentage
    ],
)
def test_accepts_numbers_from_the_calculations(text):
    result = check_text(text, ALLOWED)
    assert result.ok, result.problems


@pytest.mark.parametrize(
    ("text", "bad"),
    [
        ("Oylik to'lov 8 340 000 so'm.", "8 340 000"),  # the wrong figure from our first draft
        ("Oylik to'lov 7 846 570 so'm.", "7 846 570"),  # one so'm off
        ("Oylik to'lov taxminan 7,9 mln so'm.", "7,9 mln"),  # rounded the wrong way
        ("Oylik to'lov 9 mln so'm.", "9 mln"),
        ("Yillik stavka 22%.", "22%"),
        ("Kutilgan foyda 35 mln so'm.", "35 mln"),
        ("Kuniga 95 mijoz kutiladi.", "95"),
        ("Bozor hajmi 1,5 mlrd so'm.", "1,5 mlrd"),
        ("Прибыль составит 31,5 млн сум.", "31,5 млн"),
        ("Soliq 5% bo'ladi.", "5%"),  # small, but a percentage is always checked
        ("Zarar 3 mln so'm.", "3 mln"),
        ("Kredit 250 000 000 so'm.", "250 000 000"),
    ],
)
def test_rejects_invented_numbers(text, bad):
    result = check_text(text, ALLOWED)
    assert not result.ok
    assert [p.raw for p in result.problems] == [bad]
    assert bad in result.problems[0].context


def test_a_percentage_must_match_a_percentage():
    # 80 customers a day is allowed; "80%" is a different claim.
    assert check_text("Kuniga 80 mijoz.", ALLOWED).ok
    assert not check_text("Bozorning 80% qismi.", ALLOWED).ok


def test_only_the_wrong_numbers_are_reported():
    text = "Kredit 200 000 000 so'm, 36 oy, yillik 24%. Oylik to'lov 8,34 mln so'm."
    result = check_text(text, ALLOWED)
    assert result.checked == 4
    assert [p.raw for p in result.problems] == ["8,34 mln"]
