"""The number checker: no figure reaches the owner unless a calculator or a source produced it.

The AI writes the narrative of the plan and the chat answers. Before any of that
text is stored, every number in it is compared with the allowed set: the owner's
inputs, the calculator results, the tax rules, the figures already shown in the
plan's own tables, and facts recorded from a named source. A number that is not
there (after fair rounding) is reported, and the text is rejected.

Deliberately not checked: dates, years, article and decree numbers, links, list
numbering, and bare counts up to 12 with no unit ("3 ta ssenariy").

Uzbek and Russian text writes a decimal comma ("42,7"); English text a decimal point
("42.7") and may group thousands with commas ("1,296,000"). Pass `lang="en"` for English
text; every other language is read the Uzbek and Russian way.

What this does not prove: that a number is attached to the right thing. A text
that calls the yearly tax "the monthly payment" passes, because the figure
exists. The checker stops invented numbers, not misused ones.
"""

from __future__ import annotations

import itertools
import re
from bisect import bisect_left
from collections.abc import Iterable
from dataclasses import dataclass, field

from pydantic import BaseModel

from app.rules import load_tax_rules

# ---------------------------------------------------------------- what is skipped

_MONTHS = (
    "yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|sentyabr|oktabr|oktyabr|noyabr|dekabr|"
    "январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|октябр|ноябр|декабр"
)
_SKIP = [
    r"https?://\S+",
    r"\bwww\.\S+",
    r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:uz|com|org|net|ru|io)\b(?:/\S*)?",  # lex.uz/docs/123
    r"\b\d{4}-\d{2}-\d{2}\b",  # 2026-06-01
    r"\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b",  # 17.11.2026
    r"\b\d{1,2}:\d{2}\b",  # 09:00
    rf"\b\d{{1,2}}\s?-?\s?(?:{_MONTHS})\w*",  # 1-iyun, 15 февраля
    r"\b(?:19|20)\d{2}\s?-?\s?(?:yil|йил|год|г\.)\w*",  # 2026-yil, 2026 года
    # Decrees, laws and articles: PF-100, УП-100, ZRU-787, № 100, 461-modda, статья 461
    r"\b(?:PF|PQ|PK|VMQ|ORQ|O['ʻ’]RQ|ZRU|UP|PP|УП|ПП|ПКМ|ЗРУ|ЎРҚ)\s?[-–№]?\s?\d+",
    r"(?:№|\bNo\.?)\s?\d+",
    r"\b\d+\s?-\s?(?:modda|band|bob|son)\w*",
    r"\b(?:стать[яиюе]й?|ст\.|пункт\w*|п\.|modda\w*|band\w*)\s?\d+",
    # Ordinals: 15-sanagacha, 1-chorak, 2-yil, 15-го числа, 1-й год
    r"\b\d+\s?-\s?(?:sana|chorak|bo['ʻ’]lim|yil|oy|kun|bosqich|qadam|o['ʻ’]rin)\w*",
    r"\b\d+-(?:й|я|е|го|му|м|х|ой|ый|ая|ое)\b",
    r"^\s*#{0,6}\s*\d+[.)]\s",  # list and heading numbering (start of a line)
]
_SKIP_RE = re.compile("|".join(f"(?:{p})" for p in _SKIP), re.IGNORECASE | re.MULTILINE)

_MONTHS_EN = (
    "january|february|march|april|may|june|july|august|september|october|november|december|"
    "jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec"
)
_NOT_GROUPED = r"(?![ .,]\d)"  # "month 7 846 571" must not lose its first group
_SKIP_EN = [
    *_SKIP,
    rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s(?:of\s)?(?:{_MONTHS_EN})\b",  # 1 June, 15th of March
    rf"\b(?:{_MONTHS_EN})\.?\s\d{{1,2}}(?:st|nd|rd|th)?\b{_NOT_GROUPED}",  # June 1, June 1st
    r"\b\d+(?:st|nd|rd|th)\b",  # 15th, 2nd year
    # Article 461, section 3, step 2, month 18, year 2
    (
        r"\b(?:articles?|art\.|sections?|clauses?|paragraphs?|chapters?|items?|pages?|steps?|"
        rf"stages?|phases?|years?|months?|quarters?)\s?\d{{1,3}}\b{_NOT_GROUPED}"
    ),
]
_SKIP_EN_RE = re.compile("|".join(f"(?:{p})" for p in _SKIP_EN), re.IGNORECASE | re.MULTILINE)

_SPACES = str.maketrans({" ": " ", " ": " ", " ": " ", " ": " "})

# ---------------------------------------------------------------- reading numbers

_NUMBER_RE = re.compile(
    r"(?<![\w.,])"
    r"(\d{1,3}(?: \d{3})+(?:[.,]\d+)?"  # 1 296 000 or 1 296 000,5
    r"|\d{1,3}(?:,\d{3}){2,}(?:\.\d+)?"  # 1,296,000
    r"|\d{1,3}(?:\.\d{3}){2,}(?:,\d+)?"  # 1.296.000
    r"|\d+(?:[.,]\d+)?)"  # 80, 42,7, 0.24
    r"(?!\d)"
)
# English: one comma group is enough ("12,500"), and a point after it is a decimal.
_NUMBER_EN_RE = re.compile(
    r"(?<![\w.,])"
    r"(\d{1,3}(?: \d{3})+(?:[.,]\d+)?"  # 1 296 000 or 1 296 000.5
    r"|\d{1,3}(?:,\d{3})+(?:\.\d+)?"  # 1,296,000, 12,500, 1,296.5
    r"|\d{1,3}(?:\.\d{3}){2,}(?:,\d+)?"  # 1.296.000
    r"|\d+(?:[.,]\d+)?)"  # 80, 42.7, 0.24
    r"(?!\d)"
)
_COMMA_GROUPED_RE = re.compile(r"^\d{1,3}(?:,\d{3})+(?:\.\d+)?$")
_MAGNITUDES = {
    "ming": 1e3, "тыс": 1e3,
    "mln": 1e6, "млн": 1e6, "million": 1e6, "миллион": 1e6,
    "mlrd": 1e9, "млрд": 1e9, "milliard": 1e9, "миллиард": 1e9,
    "trln": 1e12, "трлн": 1e12,
}  # fmt: skip
_MAGNITUDES_EN = _MAGNITUDES | {
    "thousand": 1e3, "billion": 1e9, "bn": 1e9, "trillion": 1e12, "trn": 1e12,
}  # fmt: skip
_MAGNITUDE_RE = re.compile(r"\s?(" + "|".join(_MAGNITUDES) + r")", re.IGNORECASE)
_MAGNITUDE_EN_RE = re.compile(r"\s?(" + "|".join(_MAGNITUDES_EN) + r")", re.IGNORECASE)
_THOUSANDS_K_RE = re.compile(r"k(?![^\W\d_])", re.IGNORECASE)  # "800k", but not "800 km"
_PERCENT_RE = re.compile(r"\s?(%|foiz|процент)", re.IGNORECASE)
_PERCENT_EN_RE = re.compile(r"\s?(%|percent|per\s?cent|pct\b)", re.IGNORECASE)
_CURRENCY_RE = re.compile(r"\s?(so['ʻ’`]m|сум|сўм|uzs|usd|dollar|доллар|\$|€)", re.IGNORECASE)
_CURRENCY_EN_RE = re.compile(r"\s?(so['ʻ’`]m|soums?|sums?\b|uzs|usd|dollars?|\$|€)", re.IGNORECASE)
_RANGE_GAP_RE = re.compile(r"^\s?[–—-]\s?$")
_RANGE_GAP_EN_RE = re.compile(r"^\s?[–—-]\s?$|^\s+to\s+$", re.IGNORECASE)


@dataclass(frozen=True)
class _Reading:
    """How one family of languages writes numbers."""

    english: bool
    skip: re.Pattern
    number: re.Pattern
    magnitudes: dict[str, float]
    magnitude: re.Pattern
    percent: re.Pattern
    currency: re.Pattern
    range_gap: re.Pattern


_UZ_RU = _Reading(
    False, _SKIP_RE, _NUMBER_RE, _MAGNITUDES, _MAGNITUDE_RE, _PERCENT_RE, _CURRENCY_RE,
    _RANGE_GAP_RE,
)  # fmt: skip
_EN = _Reading(
    True, _SKIP_EN_RE, _NUMBER_EN_RE, _MAGNITUDES_EN, _MAGNITUDE_EN_RE, _PERCENT_EN_RE,
    _CURRENCY_EN_RE, _RANGE_GAP_EN_RE,
)  # fmt: skip


def _reading(lang: str | None) -> _Reading:
    return _EN if lang == "en" else _UZ_RU


MAX_BARE_COUNT = 12  # "3 ta ssenariy", "12 bo'lim": counts this small are not checked
ROUND_NUMBER_SLACK = 0.025  # "8 000 000" may stand for a value within 2.5%


@dataclass
class Found:
    """One number as it appears in a text."""

    raw: str
    start: int
    end: int
    values: list[float]  # more than one when the notation is ambiguous ("7,846")
    tolerance: float  # half of the last digit shown, in the number's own units
    percent: bool = False
    money: bool = False
    scaled: bool = False  # has a word like "mln"
    grouped: bool = False  # written with thousands separators
    multiplier: float = field(default=1.0, repr=False)


def _parse_en(raw: str) -> tuple[list[float], int, bool]:
    """English: a point is a decimal mark, a comma before three digits groups thousands."""
    if " " in raw:
        return _parse(raw)
    if _COMMA_GROUPED_RE.match(raw):
        whole, _, frac = raw.replace(",", "").partition(".")
        return [float(f"{whole}.{frac or 0}")], len(frac), True
    if raw.count(".") >= 2:
        return _parse(raw)  # 1.296.000
    sep = "," if "," in raw else "." if "." in raw else None
    if sep is None:
        return [float(raw)], 0, False
    whole, frac = raw.split(sep)  # 42.7, or a stray decimal comma (42,7) read the same way
    return [float(f"{whole}.{frac}")], len(frac), False


def _parse(raw: str) -> tuple[list[float], int, bool]:
    """Values, decimals shown and whether thousands were grouped."""
    if " " in raw:
        whole, _, frac = raw.replace(" ", "").replace(",", ".").partition(".")
        return [float(f"{whole}.{frac or 0}")], len(frac), True
    for group, decimal in ((",", "."), (".", ",")):
        if raw.count(group) >= 2:
            whole, _, frac = raw.replace(group, "").partition(decimal)
            return [float(f"{whole}.{frac or 0}")], len(frac), True
    sep = "," if "," in raw else "." if "." in raw else None
    if sep is None:
        return [float(raw)], 0, False
    whole, frac = raw.split(sep)
    values = [float(f"{whole}.{frac}")]
    if len(frac) == 3 and whole != "0":
        values.append(float(whole + frac))  # "7,846" could also mean 7846
    return values, len(frac), False


def extract_numbers(text: str, lang: str | None = None) -> list[Found]:
    """Every number in the text that is a quantity (not a date, link or reference).

    `lang="en"` reads English notation; anything else the Uzbek and Russian one.
    """
    rules = _reading(lang)
    parse = _parse_en if rules.english else _parse
    text = text.translate(_SPACES)
    text = rules.skip.sub(lambda m: " " * len(m.group()), text)

    found: list[Found] = []
    for match in rules.number.finditer(text):
        raw = match.group(1)
        values, decimals, grouped = parse(raw)
        end = match.end()
        multiplier = 1.0
        if mag := rules.magnitude.match(text, end):
            multiplier = rules.magnitudes[mag.group(1).lower()]
            end = mag.end()
            while end < len(text) and text[end].isalpha():  # "mln." / "миллионов"
                end += 1
        elif rules.english and (k := _THOUSANDS_K_RE.match(text, end)):
            multiplier = 1e3  # "800k"
            end = k.end()
        percent = False
        if pct := rules.percent.match(text, end):
            percent = True
            end = pct.end()
        money = bool(rules.currency.match(text, end))

        unit = 10.0**-decimals
        if multiplier == 1.0 and decimals == 0 and values[0] >= 1000:
            # A round figure written in full ("8 000 000") is a rounded one.
            digits = re.sub(r"\D", "", raw)
            zeros = len(digits) - len(digits.rstrip("0"))
            if zeros >= 3:  # rounded to thousands or coarser; "7 846 570" is exact
                unit = min(10.0**zeros, 2 * ROUND_NUMBER_SLACK * values[0])
        found.append(
            Found(
                raw=text[match.start() : end].strip(),
                start=match.start(),
                end=end,
                values=[v * multiplier for v in values],
                tolerance=unit * multiplier / 2,
                percent=percent,
                money=money,
                scaled=multiplier != 1.0,
                grouped=grouped,
                multiplier=multiplier,
            )
        )

    # "24–28%" and "5–7 mln": the first number of a range takes the unit of the second.
    for first, second in itertools.pairwise(found):
        if (
            not first.percent
            and not first.scaled
            and rules.range_gap.match(text[first.end : second.start])
        ):
            first.percent = second.percent
            first.money = first.money or second.money
            if second.scaled:
                first.values = [v * second.multiplier for v in first.values]
                first.tolerance *= second.multiplier
                first.multiplier = second.multiplier
                first.scaled = True
    return found


def _is_exempt(n: Found) -> bool:
    if n.percent or n.money or n.scaled or n.grouped or len(n.values) > 1:
        return False
    value = n.values[0]
    if not value.is_integer():
        return False
    return value <= MAX_BARE_COUNT or 1990 <= value <= 2100  # small count, or a year


# ---------------------------------------------------------------- the allowed set


class Allowed:
    """Numbers a text may quote: plain quantities and percentages kept apart.

    `lang` is the language of the texts to be checked against it (see `check_text`).
    """

    def __init__(
        self,
        plain: Iterable[float] = (),
        percent: Iterable[float] = (),
        lang: str | None = None,
    ):
        self.plain = sorted({abs(float(v)) for v in plain})
        self.percent = sorted({abs(float(v)) for v in percent})
        self.lang = lang

    @staticmethod
    def _near(values: list[float], target: float, tolerance: float) -> bool:
        slack = tolerance * (1 + 1e-9) + 1e-9
        i = bisect_left(values, target - slack)
        return i < len(values) and values[i] <= target + slack

    def accepts(self, n: Found) -> bool:
        # A number without a unit may be either kind ("24 dan 28% gacha").
        pools = [self.percent] if n.percent else [self.plain, self.percent]
        return any(self._near(pool, abs(v), n.tolerance) for pool in pools for v in n.values)


def _walk(value, out: list[float]) -> None:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, (int, float)):
        out.append(float(value))
    elif isinstance(value, dict):
        for item in value.values():
            _walk(item, out)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _walk(item, out)


def _block_texts(sections: list[dict]) -> Iterable[str]:
    for section in sections:
        for block in section["blocks"]:
            if "text" in block:
                yield block["text"]
            for pair in block.get("items", []):
                yield from ([pair] if isinstance(pair, str) else pair)
            for row in block.get("rows", []):
                yield from row


def allowed_numbers(
    view: dict,
    sections: list[dict] | None = None,
    facts: Iterable[tuple[float, str | None]] = (),
    extra: Iterable[float] = (),
    lang: str | None = None,
) -> Allowed:
    """Everything a text about this business may quote.

    `view` is the business view, `sections` the plan tables already shown to the
    owner, `facts` the (value, unit) pairs recorded from named sources, `extra`
    the figures returned by what-if calculations the agent asked for, `lang` the
    language the sections are written in (and the texts to be checked will be).
    """
    raw: list[float] = list(extra)
    _walk(view["inputs"], raw)
    results = view["results"]
    if results["model"].get("loan_schedule"):
        # The month-by-month rows are left out: nearly two hundred figures that no
        # text needs, each one a chance for an invented number to match by accident.
        # The yearly totals shown in the plan are allowed through `sections`.
        schedule = {k: v for k, v in results["model"]["loan_schedule"].items() if k != "rows"}
        results = results | {"model": results["model"] | {"loan_schedule": schedule}}
    _walk(results, raw)
    _walk(load_tax_rules().model_dump(mode="json"), raw)

    plain = list(raw)
    # Shares and rates are stored as fractions and written as percentages.
    percent = [v * 100 for v in raw if 0 < abs(v) < 1]

    for text in _block_texts(sections or []):
        for n in extract_numbers(text, lang):
            (percent if n.percent else plain).extend(n.values)

    for value, unit in facts:
        (percent if unit == "%" else plain).append(value)
    return Allowed(plain, percent, lang)


# ---------------------------------------------------------------- the check


class Problem(BaseModel):
    raw: str
    context: str


class CheckResult(BaseModel):
    ok: bool
    checked: int
    problems: list[Problem]


def check_text(text: str, allowed: Allowed, lang: str | None = None) -> CheckResult:
    """Report every number in `text` that is not in the allowed set.

    `lang` is the language of `text`; by default the one the allowed set was built for.
    """
    lang = lang or allowed.lang
    flat = text.translate(_SPACES)
    problems = []
    checked = 0
    for n in extract_numbers(text, lang):
        if _is_exempt(n):
            continue
        checked += 1
        if not allowed.accepts(n):
            context = flat[max(0, n.start - 40) : n.end + 40].replace("\n", " ").strip()
            problems.append(Problem(raw=n.raw, context=context))
    return CheckResult(ok=not problems, checked=checked, problems=problems)
