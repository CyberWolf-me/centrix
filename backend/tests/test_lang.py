"""One language in a sentence: names quoted in another alphabet are left out."""

from app.lang import at_home


def test_a_cyrillic_name_leaves_an_uzbek_or_english_sentence():
    uz = "Eng ko'p O'zbekiston Milliy banki (NBU) «Для всех» beradi: 13 oyga yillik 18%."
    assert (
        at_home(uz, "uz") == "Eng ko'p O'zbekiston Milliy banki (NBU) beradi: 13 oyga yillik 18%."
    )
    en = "If you may need it sooner: ABB Davr Bank “Надёжные сбережения” at 17% a year."
    assert at_home(en, "en") == "If you may need it sooner: ABB Davr Bank at 17% a year."


def test_russian_and_latin_names_stay():
    ru = "Больше всего даёт NBU «Для всех»: 18% годовых."
    assert at_home(ru, "ru") == ru
    uz = "TBC Bank «Salom» kartasi har bir xariddan 1% qaytaradi."
    assert at_home(uz, "uz") == uz
    assert at_home("", "uz") == ""
