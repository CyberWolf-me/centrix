"""The languages Mizon speaks: Uzbek (Latin) first, then Russian and English."""

from __future__ import annotations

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
