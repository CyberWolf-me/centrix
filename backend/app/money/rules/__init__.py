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


# ---------------------------------------------------------------- investments


class Investment(_Model):
    """A place for spare money besides a deposit, as its own page describes it. `rate` (percent a
    year) is set only where the page publishes one; nothing here is a promised return."""

    key: str
    kind: Literal["bond", "gold", "shares", "business", "crypto"]
    provider: Label
    name: Label
    rate: float | None = None
    term_months: int | None = None
    tone: Literal["low", "medium", "high"]
    chip: Label
    note: Label
    tax: Label
    tax_url: str = ""
    url: str
    quote: str = ""
    verified: bool
    as_of: date | None = None
    # Gold: the smallest bar's price, and a 10 g bar sold today, bought back today, sold before.
    price: int | None = None
    price_grams: int | None = None
    sale: int | None = None
    buy_back: int | None = None
    sale_before: int | None = None
    before: date | None = None

    @property
    def price_change(self) -> float | None:
        """Percent the sale price moved since `before`."""
        if not self.sale or not self.sale_before:
            return None
        return round((self.sale / self.sale_before - 1) * 100, 1)

    @property
    def sold_back(self) -> float | None:
        """Percent gained or lost by buying at the earlier sale price and selling back today."""
        if not self.buy_back or not self.sale_before:
            return None
        return round((self.buy_back / self.sale_before - 1) * 100, 1)

    def view(self, lang: str | None) -> dict:
        from app.lang import pick

        return {
            "key": self.key,
            "kind": self.kind,
            "provider": pick(lang, *self.provider),
            "name": pick(lang, *self.name),
            "rate": self.rate,
            "term_months": self.term_months,
            "tone": self.tone,
            "chip": pick(lang, *self.chip),
            "note": pick(lang, *self.note),
            "tax": pick(lang, *self.tax),
            "url": self.url,
            "as_of": self.as_of.isoformat() if self.as_of else None,
            "price": self.price,
            "price_grams": self.price_grams,
            "price_change": self.price_change,
            "sold_back": self.sold_back,
            "before": self.before.isoformat() if self.before else None,
        }


class Inflation(_Model):
    value: float
    period: str
    url: str
    quote: str = ""


class InvestmentRules(_Model):
    as_of: date
    inflation: Inflation
    options: list[Investment] = []


@lru_cache
def load_investments() -> InvestmentRules:
    rules = InvestmentRules.model_validate(_read("investments.yaml"))
    options = [o.model_copy(update={"as_of": o.as_of or rules.as_of}) for o in rules.options]
    return rules.model_copy(update={"options": [o for o in options if o.verified]})
