"""Places for money besides a deposit: every option has its source, and no return is invented."""

from app.money import rules


def test_every_option_has_a_source_and_three_languages():
    book = rules.load_investments()
    assert {o.kind for o in book.options} >= {"bond", "gold", "business", "crypto"}
    for option in book.options:
        assert option.verified and option.url.startswith("https://") and option.quote
        for label in (option.provider, option.name, option.chip, option.note, option.tax):
            assert len(label) == 3 and all(label)
        assert option.as_of is not None


def test_a_rate_only_where_the_page_publishes_one():
    by_key = {o.key: o for o in rules.load_investments().options}
    assert by_key["gov_bill"].rate == 11.62
    for key in ("gold_bar", "shares", "iman", "crypto"):
        assert by_key[key].rate is None
        assert by_key[key].view("en")["rate"] is None


def test_gold_is_counted_from_the_published_prices():
    gold = next(o for o in rules.load_investments().options if o.kind == "gold")
    # 17 803 000 today against 16 634 000 a year before; bought back today for 14 213 000.
    assert gold.price_change == 7.0
    assert gold.sold_back == -14.6
    view = gold.view("ru")
    assert view["name"] == "Золотой слиток, 999,9" and view["price_grams"] == 5
