"""One kind of business, whichever it is: one of our twelve types, or one the owner named.

`type_profile(key, custom)` returns a `TypeProfile`, the same shape as a benchmark type, so
every calculator, the map, the suggestions and the plan treat both alike.

A custom kind ("private clinic") has names, an activity, map categories and notes from the
classifier (`app.agent.classify`), never figures. Its typical figures are a ROUGH profile our
own code computes: the median of our types with the same activity. They are labelled as such
everywhere, and stand in only for what the owner left to Centrix until research replaces them.
"""

from __future__ import annotations

from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.rules import BusinessType, StartupCost, load_benchmarks

CUSTOM = "custom"
# The figures an owner may leave to Centrix; research may set them from a recorded fact.
FIGURES = ("avg_check", "customers_per_day", "startup_cost")
FigureName = Literal["avg_check", "customers_per_day", "startup_cost"]
Activity = Literal["catering", "trade", "services"]
ROUGH_SOURCE = "rough: average of similar businesses Centrix knows"
MAX_CATEGORIES = 6
MAX_NOTES = 3

# The place categories of the map data (geo/places.json.gz). A custom kind may use only these.
CATEGORIES = frozenset(
    {
        "bakery",
        "bank_branch",
        "barber",
        "beauty_salon",
        "books",
        "butcher",
        "cafe",
        "canteen",
        "car_parts",
        "car_service",
        "car_wash",
        "clinic",
        "clothing",
        "coffee_shop",
        "confectionery",
        "copy_center",
        "cosmetics",
        "coworking",
        "dentist",
        "dessert_shop",
        "diagnostics_lab",
        "electronics",
        "fast_food",
        "fitness",
        "fuel_station",
        "gaming_club",
        "grocery",
        "hardware",
        "kids_club",
        "kids_goods",
        "pharmacy",
        "phone_repair",
        "phone_shop",
        "produce",
        "stationery",
        "supermarket",
        "tea_house",
        "tire_service",
        "tutoring_center",
    }
)


def categories(values) -> list[str]:
    """Only known map categories, each once, in the given order, at most MAX_CATEGORIES."""
    out: list[str] = []
    for value in values or []:
        key = str(value or "").strip().lower()
        if key in CATEGORIES and key not in out:
            out.append(key)
    return out[:MAX_CATEGORIES]


class FigureSource(BaseModel):
    """Where one figure comes from: the owner, research (a recorded fact) or the rough profile."""

    model_config = ConfigDict(extra="ignore")

    source: Literal["owner", "research", "rough"]
    fact_id: int | None = None
    url: str | None = None
    title: str | None = None
    label: str | None = None


class CustomType(BaseModel):
    """A kind of business the owner named, as stored with the business (`custom_type`)."""

    model_config = ConfigDict(extra="ignore")

    text: str = Field("", max_length=120)
    names: dict[str, str]
    activity: Activity
    competitors: list[str] = []
    complements: list[str] = []
    # Short facts the owner should check ("a medical licence is required"), never figures.
    notes: list[dict[str, str]] = []
    # The most similar of our types, for nothing numeric.
    closest: str | None = None
    figures: dict[str, FigureSource] = {}

    @field_validator("names")
    @classmethod
    def _names(cls, value: dict[str, str]) -> dict[str, str]:
        clean = {k: " ".join(str(v or "").split())[:60] for k, v in value.items()}
        clean = {k: v for k, v in clean.items() if k in ("uz", "ru", "en") and v}
        if not clean:
            raise ValueError("a custom business needs a name")
        if " " in clean.get("en", "") and clean["en"].istitle():
            clean["en"] = clean["en"][:1] + clean["en"][1:].lower()  # "Tailoring workshop"
        first = clean.get("uz") or clean.get("ru") or clean.get("en")
        return {lang: clean.get(lang) or first for lang in ("uz", "ru", "en")}

    @field_validator("competitors", "complements", mode="before")
    @classmethod
    def _categories(cls, value) -> list[str]:
        return categories(value if isinstance(value, list) else [])

    @field_validator("notes", mode="before")
    @classmethod
    def _notes(cls, value) -> list[dict[str, str]]:
        out = []
        for note in value if isinstance(value, list) else []:
            if not isinstance(note, dict):
                continue
            texts = {k: " ".join(str(note.get(k) or "").split())[:220] for k in ("uz", "ru", "en")}
            # A note is a fact to check, never a figure: one with a digit is dropped.
            if not all(texts.values()) or any(ch.isdigit() for t in texts.values() for ch in t):
                continue
            out.append(texts)
        return out[:MAX_NOTES]

    @field_validator("closest", mode="before")
    @classmethod
    def _closest(cls, value) -> str | None:
        return value if isinstance(value, str) and value in load_benchmarks().types else None

    @model_validator(mode="after")
    def _apart(self) -> CustomType:
        # A category is never both a competitor and a complement.
        self.complements = [c for c in self.complements if c not in self.competitors]
        return self

    def source_of(self, figure: str) -> str:
        found = self.figures.get(figure)
        return found.source if found else "owner"

    def left_to_centrix(self) -> list[str]:
        """The figures the owner did not give and research has not found yet."""
        return [f for f in FIGURES if self.source_of(f) == "rough"]


class TypeProfile(BusinessType):
    """A benchmark type with its key; for a custom kind, also what the owner named."""

    key: str
    custom: CustomType | None = None
    # True when the figures are the rough average of similar types, not about this business.
    rough: bool = False


def _mid(values: list[float]) -> int:
    return round(median(values))


def rough_figures(activity: str) -> dict:
    """The median of our types with this activity: typical figures for an unknown kind.

    Computed by our code from our own benchmarks, never by the AI. Every type is used when
    no type has the activity.
    """
    types = list(load_benchmarks().types.values())
    same = [t for t in types if t.activity == activity] or types
    costs = [t.startup_cost for t in same if t.startup_cost]
    return {
        "customers_per_day": tuple(_mid([t.customers_per_day[i] for t in same]) for i in range(3)),
        "avg_check": tuple(_mid([t.avg_check[i] for t in same]) for i in range(3)),
        "gross_margin": round(median(t.gross_margin for t in same), 2),
        "fixed_costs_month": tuple(_mid([t.fixed_costs_month[i] for t in same]) for i in range(3)),
        "open_days_per_month": _mid([t.open_days_per_month for t in same]),
        "startup_cost": StartupCost(
            low=_mid([c.low for c in costs]),
            high=_mid([c.high for c in costs]),
            source=ROUGH_SOURCE,
        )
        if costs
        else None,
    }


def custom_profile(custom: CustomType | dict) -> TypeProfile:
    kind = custom if isinstance(custom, CustomType) else CustomType.model_validate(custom)
    return TypeProfile(
        key=CUSTOM,
        names=dict(kind.names),
        activity=kind.activity,
        competitors=list(kind.competitors),
        complements=list(kind.complements),
        custom=kind,
        rough=True,
        **rough_figures(kind.activity),
    )


def type_profile(key: str, custom: CustomType | dict | None = None) -> TypeProfile | None:
    """The profile of one of our types, or of a custom kind; None for an unknown key."""
    if key == CUSTOM:
        return custom_profile(custom) if custom else None
    spec = load_benchmarks().types.get(key)
    if spec is None:
        return None
    return TypeProfile(key=key, **spec.model_dump())


def profile_of(business) -> TypeProfile | None:
    """The profile of a stored business (a `Business` row or the `business` of a view)."""
    if isinstance(business, dict):
        return type_profile(business.get("business_type") or "", business.get("custom"))
    return type_profile(business.business_type, getattr(business, "custom_type", None))


def resolve(kind: str | BusinessType | None) -> BusinessType | None:
    """A key, or a profile already resolved, as a profile (or None)."""
    if kind is None or isinstance(kind, BusinessType):
        return kind
    return type_profile(kind)
