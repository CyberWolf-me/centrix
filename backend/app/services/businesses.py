"""Creating a business, changing its inputs, and reading its current state."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.calc.tax import LegalForm
from app.db import Business, InputSet, ModelRun
from app.events import publish
from app.lang import LANGS, Lang
from app.market import place_label
from app.rules.profile import (
    CUSTOM,
    FIGURES,
    CustomType,
    FigureName,
    FigureSource,
    TypeProfile,
    profile_of,
    type_profile,
)
from app.services.instant import Inputs, compute_results, default_inputs


class BusinessCreate(BaseModel):
    business_type: str
    description: str = ""
    language: Lang = "uz"
    stage: Literal["new", "existing"] = "new"
    region: str | None = None
    district: str | None = None
    lat: float | None = None
    lon: float | None = None
    legal_form: LegalForm | None = None
    own_funds: int = Field(0, ge=0)
    loan_amount: int = Field(0, ge=0)
    business_age_months: int = Field(0, ge=0)
    collateral_value: int = Field(0, ge=0)
    # Anything the owner already knows, in the shape of Inputs; replaces the defaults.
    overrides: dict = {}
    # business_type "custom": the kind the owner named, as POST /meta/classify-business gave it.
    custom: CustomType | None = None
    # Custom kinds only: the figures the owner left to Centrix ("I don't know"). Until research
    # finds them they are the rough profile, labelled as such; overrides for them are ignored.
    find_out: list[FigureName] = []


class UnknownBusinessType(Exception):
    pass


def deep_merge(base: dict, patch: dict) -> dict:
    """Copy of `base` with `patch` applied. Dicts merge; everything else is replaced."""
    out = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _store(db: Session, business: Business, inputs: Inputs, version: int, source: str) -> dict:
    """Save an input version with its results and tell the browser."""
    results = compute_results(inputs, profile_of(business))
    db.add(
        InputSet(
            business_id=business.id,
            version=version,
            source=source,
            data=inputs.model_dump(mode="json"),
        )
    )
    db.add(ModelRun(business_id=business.id, input_version=version, results=results))
    publish(db, business.id, "results.updated", {"version": version, "source": source})
    db.commit()
    return results


def _custom(payload: BusinessCreate) -> CustomType | None:
    """The custom kind with where each of its figures comes from: the owner, or the rough
    profile for the ones left to Centrix."""
    if payload.business_type != CUSTOM:
        return None
    if payload.custom is None:
        raise UnknownBusinessType(CUSTOM)
    figures = {
        name: FigureSource(source="rough" if name in payload.find_out else "owner")
        for name in FIGURES
    }
    return payload.custom.model_copy(update={"figures": figures})


def _left_out(overrides: dict, profile: TypeProfile) -> dict:
    """The owner's overrides without the figures left to Centrix, and the rough start-up cost
    in place of the cost (the defaults would take it from the owner's money otherwise)."""
    left = profile.custom.left_to_centrix() if profile.custom else []
    if not left:
        return overrides
    assumptions = dict(overrides.get("assumptions") or {})
    if "avg_check" in left:
        assumptions.pop("avg_check", None)
    if "customers_per_day" in left:
        assumptions.pop("customers_per_day", None)
    if "startup_cost" in left:
        assumptions.pop("startup_costs", None)
        if profile.startup_cost:
            middle = (profile.startup_cost.low + profile.startup_cost.high) // 2
            assumptions["startup_costs"] = [{"item": "startup_total", "amount": middle}]
    return {**overrides, "assumptions": assumptions}


def draft_inputs(payload: BusinessCreate) -> tuple[TypeProfile, CustomType | None, Inputs]:
    """The profile, the custom kind (if any) and the first inputs of a business not saved yet.

    Raises UnknownBusinessType for a type we do not know, ValidationError for bad inputs.
    """
    custom = _custom(payload)
    profile = type_profile(payload.business_type, custom)
    if profile is None:
        raise UnknownBusinessType(payload.business_type)
    defaults = default_inputs(
        profile,
        legal_form=payload.legal_form,
        own_funds=payload.own_funds,
        loan_amount=payload.loan_amount,
        business_age_months=payload.business_age_months,
        collateral_value=payload.collateral_value,
    )
    merged = deep_merge(defaults.model_dump(mode="json"), _left_out(payload.overrides, profile))
    return profile, custom, Inputs.model_validate(merged)


def create_business(db: Session, payload: BusinessCreate) -> Business:
    _profile, custom, inputs = draft_inputs(payload)

    business = Business(
        business_type=payload.business_type,
        custom_type=custom.model_dump(mode="json") if custom else None,
        description=payload.description,
        language=payload.language,
        stage=payload.stage,
        region=payload.region,
        district=payload.district,
        lat=payload.lat,
        lon=payload.lon,
    )
    db.add(business)
    db.flush()
    publish(db, business.id, "business.created", {})
    _store(db, business, inputs, version=1, source="defaults")
    return business


def latest_inputs(db: Session, business_id: str) -> InputSet | None:
    return db.scalars(
        select(InputSet)
        .where(InputSet.business_id == business_id)
        .order_by(InputSet.version.desc())
        .limit(1)
    ).first()


def latest_run(db: Session, business_id: str) -> ModelRun | None:
    return db.scalars(
        select(ModelRun)
        .where(ModelRun.business_id == business_id)
        .order_by(ModelRun.input_version.desc(), ModelRun.id.desc())
        .limit(1)
    ).first()


# Where each figure an owner may leave to Centrix lives in the assumptions.
FIGURE_FIELDS = {
    "avg_check": "avg_check",
    "customers_per_day": "customers_per_day",
    "startup_cost": "startup_costs",
}


def set_figure_sources(business: Business, sources: dict[str, FigureSource]) -> None:
    """Record where figures of a custom kind now come from (committed with the next store)."""
    if not business.custom_type or not sources:
        return
    custom = CustomType.model_validate(business.custom_type)
    figures = {**custom.figures, **sources}
    # A new dict, so the JSON column is seen as changed.
    business.custom_type = custom.model_copy(update={"figures": figures}).model_dump(mode="json")


def update_inputs(db: Session, business: Business, patch: dict, source: str = "owner") -> None:
    """Apply a partial change to the inputs and recalculate everything."""
    current = latest_inputs(db, business.id)
    merged = deep_merge(current.data, patch)
    inputs = Inputs.model_validate(merged)
    if source == "owner" and business.custom_type:
        # The owner's own figure replaces a rough or researched one.
        changed = patch.get("assumptions") if isinstance(patch.get("assumptions"), dict) else {}
        set_figure_sources(
            business,
            {
                name: FigureSource(source="owner")
                for name, field in FIGURE_FIELDS.items()
                if field in changed
            },
        )
    _store(db, business, inputs, version=current.version + 1, source=source)


def view(db: Session, business: Business) -> dict:
    """The whole current state of a business, as the browser needs it."""
    inputs = latest_inputs(db, business.id)
    run = latest_run(db, business.id)
    profile = profile_of(business)
    return {
        "business": {
            "id": business.id,
            # SQLite drops the time zone; the stored value is always UTC.
            "created_at": business.created_at.replace(tzinfo=None).isoformat(timespec="seconds")
            + "Z",
            "language": business.language,
            "description": business.description,
            "business_type": business.business_type,
            # The kind's name in every language: one of ours, or the one the owner named.
            "type_names": dict(profile.names) if profile else None,
            # A kind the owner named: names, map categories, notes, where each figure comes from.
            "custom": business.custom_type,
            "stage": business.stage,
            "region": business.region,
            "district": business.district,
            "place": {
                lang: place_label(business.district, business.region, lang) for lang in LANGS
            },
            "lat": business.lat,
            "lon": business.lon,
        },
        "inputs_version": inputs.version,
        "inputs_source": inputs.source,
        "inputs": inputs.data,
        "results": run.results,
    }


def delete_business(db: Session, business: Business) -> None:
    """Remove a business and everything stored for it."""
    # Every other table points at the business with ON DELETE CASCADE.
    db.execute(delete(Business).where(Business.id == business.id))
    db.commit()
