"""The languages Centrix speaks: Uzbek (Latin) first, then Russian and English."""

from __future__ import annotations

import re
from typing import Literal

Lang = Literal["uz", "ru", "en"]
LANGS: tuple[Lang, ...] = ("uz", "ru", "en")


def normal(lang: str | None, fallback: Lang = "uz") -> Lang:
    """A known language code, or the fallback for anything else."""
    return lang if lang in LANGS else fallback  # type: ignore[return-value]


def pick[T](lang: str | None, uz: T, ru: T, en: T | None = None) -> T:
    """The variant for `lang`. English falls back to Uzbek only while a text has no English yet."""
    if lang == "ru":
        return ru
    if lang == "en":
        return uz if en is None else en
    return uz


_QUOTED = re.compile(r"\s*[«“\"]([^«»“”\"]{1,80})[»”\"]")
_CYRILLIC = re.compile(r"[\u0400-\u04ff]")


def at_home(text: str, lang: str | None) -> str:
    """`text`, written in `lang`, without a name quoted in another alphabet: a bank's product
    called «Для всех» on its Russian page is named by its bank and its rate in an Uzbek or an
    English sentence. Russian keeps every name (Latin names are at home everywhere)."""
    if lang == "ru" or not text:
        return text
    return _QUOTED.sub(lambda m: "" if _CYRILLIC.search(m.group(1)) else m.group(0), text).strip()


# Names the app itself gives (a pot it opens), in each language: shown in the screen's language
# whichever language they were given in.
TAX_POT = ("Soliq uchun", "На налоги", "Taxes")
_KNOWN = (TAX_POT,)


def known(name: str, lang: str | None) -> str:
    """`name` in `lang` when it is one of the names the app gives; the user's own names stay."""
    for names in _KNOWN:
        if name in names:
            return pick(normal(lang), *names)
    return name
