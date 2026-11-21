"""Loads the rules files (tax, loan products, benchmarks) into typed objects.

Rules are data, not code: every rate and threshold lives in YAML with its source,
so it can be checked and updated without touching the calculators.
"""

from __future__ import annotations

from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field

RULES_DIR = Path(__file__).parent


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# ---------------------------------------------------------------- tax


class DatedValue(_Model):
    valid_from: date = Field(alias="from")
    value: int
    source: str
    note: str | None = None


class CeilingA(_Model):
    bhm_multiple: int
    valid_from: date = Field(alias="from")
    source: str


class CeilingB(_Model):
    amount: int
    source: str


class TurnoverTaxRules(_Model):
    rate_company: float
    rate_sole_trader: float
    source: str
    note: str | None = None
    ceiling_reading_a: CeilingA
    ceiling_reading_b: CeilingB
    near_ceiling_share: float


class SimplifiedVatRules(_Model):
    rate: float
    valid_from: date
    valid_to: date
    activities: list[str]
    source: str
    note: str | None = None


class VatRules(_Model):
    rate: float
    catering_refund_share: float
    catering_refund_from: date
    source: str


class ProfitTaxRules(_Model):
    rate: float
    source: str


class SocialTaxRules(_Model):
    employer_rate: float
    young_worker_rate: float
    young_worker_until: date
    young_worker_min_wage_mrot_multiple: float
    sole_trader_own_bhm_per_month: float
    sole_trader_employee_bhm_per_year: float
    source: str


class PitRules(_Model):
    rate: float
    dividends_rate: float
    source: str


class SoleTraderRules(_Model):
    max_employees: int
    source: str


class UzqrRules(_Model):
    merchant_fee: float
    valid_from: date = Field(alias="from")
    source: str


class TaxRules(_Model):
    version: str
    checked: date
    bhm: list[DatedValue]
    mrot: list[DatedValue]
    turnover_tax: TurnoverTaxRules
    simplified_vat: SimplifiedVatRules
    vat: VatRules
    profit_tax: ProfitTaxRules
    social_tax: SocialTaxRules
    pit: PitRules
    sole_trader: SoleTraderRules
    uzqr: UzqrRules
    deadlines: dict[str, str]
    not_confirmed: list[str] = []

    def bhm_on(self, day: date) -> int:
        return _value_on(self.bhm, day)

    def mrot_on(self, day: date) -> int:
        return _value_on(self.mrot, day)


def _value_on(series: list[DatedValue], day: date) -> int:
    """Value in force on `day`. Before the first entry, the first entry is used."""
    ordered = sorted(series, key=lambda v: v.valid_from)
    current = ordered[0]
    for item in ordered:
        if item.valid_from <= day:
            current = item
    return current.value


# ---------------------------------------------------------------- loans

Purpose = Literal["fixed_assets", "working_capital"]
LegalForm = Literal["mchj", "yatt"]
Audience = Literal["any", "youth", "women", "family"]


class LoanProduct(_Model):
    id: str
    bank: str
    product: str
    amount_min: int | None = None
    amount_max: int | None = None
    rate_min: float
    rate_max: float | None = None
    term_max_mo: int | dict[Purpose, int] | None = None
    grace_max_mo: int | dict[Purpose, int] | None = None
    collateral_ratio: float | None = None
    unsecured_max: int | None = None
    unsecured: bool = False
    min_own_share: float | None = None
    min_business_age_mo: int | dict[LegalForm, int] | None = None
    eligible_forms: list[LegalForm] | None = None
    audience: Audience = "any"
    requires_business_plan: bool | None = None
    state_programme: bool = False
    source_url: str
    verified: Literal["P", "S"]
    note: str | None = None


class TypicalLoanTerms(_Model):
    collateral_ratio: float
    min_own_share: float
    source: str


class LoanRules(_Model):
    version: str
    checked: date
    typical: TypicalLoanTerms
    products: list[LoanProduct]


# ---------------------------------------------------------------- benchmarks


class StartupCost(_Model):
    low: int
    high: int
    source: str


class BusinessType(_Model):
    names: dict[str, str]
    activity: Literal["catering", "trade", "services", "other"]
    customers_per_day: tuple[int, int, int]
    avg_check: tuple[int, int, int]
    gross_margin: float
    fixed_costs_month: tuple[int, int, int]
    open_days_per_month: int
    startup_cost: StartupCost | None = None
    # Map categories of places that sell the same thing, and of places that bring customers.
    competitors: list[str] = []
    complements: list[str] = []


class FixedCostSplit(_Model):
    payroll: float
    rent: float
    other: float


class BenchmarkDefaults(_Model):
    monthly_wage: int
    fixed_cost_split: FixedCostSplit
    loan_rate: float
    loan_term_months: int
    source: str


class Benchmarks(_Model):
    version: str
    checked: date
    confidence: str
    source: str
    defaults: BenchmarkDefaults
    types: dict[str, BusinessType]


# ---------------------------------------------------------------- loaders


def _read(name: str) -> dict:
    with (RULES_DIR / name).open(encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@lru_cache
def load_tax_rules() -> TaxRules:
    return TaxRules.model_validate(_read("tax.yaml"))


@lru_cache
def load_loan_rules() -> LoanRules:
    return LoanRules.model_validate(_read("loan_products.yaml"))


@lru_cache
def load_benchmarks() -> Benchmarks:
    return Benchmarks.model_validate(_read("benchmarks.yaml"))
