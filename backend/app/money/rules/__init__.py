"""Loads the money engine's rule files into typed objects.

Every figure a calculator uses lives in YAML with its label (uz, ru, en), its source and whether
we checked it at that source. `figure(key)` returns the whole record; `need(key)` returns the value
and refuses a figure marked `verified: false` unless the caller passes `allow_unverified=True`.
"""

from __future__ import annotations

import re
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict

RULES_DIR = Path(__file__).parent

Label = tuple[str, str, str]  # uz, ru, en


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UnverifiedFigure(Exception):
    """A calculator was asked to use a figure we could not confirm at its source."""

    def __init__(self, key: str, source: str = ""):
        self.key = key
        self.source = source
        super().__init__(
            f"'{key}' is not verified at its source ({source or 'no source'}); "
            "pass allow_unverified=True to use it and label the result as unconfirmed"
        )


# ---------------------------------------------------------------- figures


class Figure(_Model):
    """One number with where it comes from."""

    value: int | float | str
    label: Label
    source: str
    verified: bool
    unit: str | None = None
    since: date | None = None
    note: str | None = None
    threshold: int | None = None
    applies_to: list[str] = []
    voluntary: bool = False

    def view(self, lang: str | None = None) -> dict:
        """The record as plain data; with `lang`, the label is one string."""
        from app.lang import pick

        label = pick(lang, *self.label) if lang else list(self.label)
        return {
            "value": self.value,
            "label": label,
            "source": self.source,
            "verified": self.verified,
            "unit": self.unit,
        }


class MacroRules(_Model):
    as_of: date
    figures: dict[str, Figure]


class TaxRules2026(_Model):
    as_of: date
    rules: dict[str, Figure]


def _read(name: str) -> dict:
    with (RULES_DIR / name).open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@lru_cache
def load_macro() -> MacroRules:
    return MacroRules.model_validate(_read("macro.yaml"))


@lru_cache
def load_tax() -> TaxRules2026:
    return TaxRules2026.model_validate(_read("tax_2026.yaml"))


def figure(key: str) -> Figure:
    """A country-wide figure (macro.yaml) or a tax rule (tax_2026.yaml) by its key."""
    found = load_macro().figures.get(key) or load_tax().rules.get(key)
    if found is None:
        raise KeyError(f"no rule figure called '{key}'")
    return found


def need(key: str, allow_unverified: bool = False) -> int | float | str:
    """The figure's value, for a calculator. Raises UnverifiedFigure for an unconfirmed one."""
    found = figure(key)
    if not found.verified and not allow_unverified:
        raise UnverifiedFigure(key, found.source)
    return found.value


# ---------------------------------------------------------------- categories

TaxClass = Literal["salary", "rent", "business_income", "business_expense", "transfer", "none"]


class Category(_Model):
    id: str
    name: Label
    icon: str
    tax_class: TaxClass = "none"
    business: bool = False  # exists only in a business workspace
    cost: bool = False  # a common category that is a business cost in a business workspace


class CategoryRules(_Model):
    categories: list[Category]

    def by_id(self) -> dict[str, Category]:
        return {c.id: c for c in self.categories}

    def ids(self, kind: str = "personal") -> list[str]:
        """The category ids a workspace of this kind may use."""
        return [c.id for c in self.categories if kind == "business" or not c.business]


@lru_cache
def load_categories() -> CategoryRules:
    return CategoryRules.model_validate(_read("categories.yaml"))


# ---------------------------------------------------------------- merchants


def plain(text: str) -> str:
    """Lower case, letters and digits only, single spaces: how names are compared."""
    return " ".join(re.sub(r"[^0-9a-zа-яёўқғҳ]+", " ", (text or "").lower()).split())


class Merchant(_Model):
    id: str
    name: str
    category: str
    patterns: list[str]
    direction: Literal["out", "in", "any"] = "out"


class Bundles(_Model):
    things: dict[str, Label]
    covers: dict[str, list[str]]  # merchant id -> the things it covers


class MerchantRules(_Model):
    merchants: list[Merchant]
    bundles: Bundles

    def match(self, text: str, direction: str = "out") -> Merchant | None:
        """The merchant whose longest pattern appears in `text` as whole words."""
        padded = f" {plain(text)} "
        best: tuple[int, Merchant] | None = None
        for merchant in self.merchants:
            if merchant.direction not in ("any", direction):
                continue
            for pattern in merchant.patterns:
                key = plain(pattern)
                if key and f" {key} " in padded and (best is None or len(key) > best[0]):
                    best = (len(key), merchant)
        return best[1] if best else None


@lru_cache
def load_merchants() -> MerchantRules:
    rules = MerchantRules.model_validate(_read("merchants.yaml"))
    known = set(load_categories().by_id())
    for merchant in rules.merchants:
        if merchant.category not in known:
            raise ValueError(f"merchant {merchant.id}: unknown category {merchant.category}")
    ids = {m.id for m in rules.merchants}
    for merchant_id, things in rules.bundles.covers.items():
        if merchant_id not in ids or not set(things) <= set(rules.bundles.things):
            raise ValueError(f"bundles: unknown merchant or thing in {merchant_id}")
    return rules


# ---------------------------------------------------------------- products


class Product(_Model):
    """A published bank product. `rate` is percent a year (for cashback: percent returned)."""

    kind: Literal["deposit", "loan", "cashback"]
    bank: str
    name: str
    rate: float
    rate_max: float | None = None  # loans: the top of the published range
    term_months: int | None = None  # None: open-ended
    min_amount: int = 0
    max_amount: int | None = None
    flexible: bool = False
    capitalised: bool = False
    url: str
    verified: bool
    as_of: date | None = None
    purpose: str | None = None  # loans: consumer | auto
    applies_to: str | None = None  # cashback: what the percent is paid on
    quote: str = ""
    note: str = ""


class ProductRules(_Model):
    as_of: date
    products: list[Product] = []


def _products(name: str) -> list[Product]:
    rules = ProductRules.model_validate(_read(name))
    return [p.model_copy(update={"as_of": p.as_of or rules.as_of}) for p in rules.products]


@lru_cache
def load_deposits() -> list[Product]:
    return _products("deposits.yaml")


@lru_cache
def load_loans() -> list[Product]:
    return _products("loans.yaml")


@lru_cache
def load_cashback() -> list[Product]:
    return _products("cashback.yaml")
