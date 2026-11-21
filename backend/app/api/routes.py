"""HTTP API used by the web app."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from app import events
from app.agent import classify, runs
from app.db import Business, Event, get_db
from app.lang import LANGS, normal
from app.market import list_places, suggest
from app.market import places as geo_places
from app.market import site as site_facts
from app.plan.i18n import STRINGS
from app.plan.render import PdfUnavailable, render_html, render_pdf
from app.rules import load_benchmarks
from app.rules.profile import (
    CUSTOM,
    CustomType,
    TypeProfile,
    categories,
    custom_profile,
    type_profile,
)
from app.services import businesses, market, plans, site
from app.services.businesses import BusinessCreate, UnknownBusinessType
from app.services.instant import compute_results
from app.services.plans import NumbersRejected, UnknownSection

router = APIRouter(prefix="/api")
Db = Annotated[Session, Depends(get_db)]


def _business(db: Session, business_id: str) -> Business:
    business = db.get(Business, business_id)
    if business is None:
        raise HTTPException(404, "business not found")
    return business


def _invalid(error: ValidationError) -> HTTPException:
    return HTTPException(422, error.errors(include_url=False, include_context=False))


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/meta/business-types")
def business_types() -> dict:
    """Business types with their default assumptions, for the start form."""
    bench = load_benchmarks()
    return {
        "confidence": bench.confidence,
        "source": bench.source,
        "types": [
            {
                "key": key,
                "names": t.names,
                "activity": t.activity,
                # The same cautious starting figures the calculators use by default.
                "avg_check": t.avg_check[0],
                "customers_per_day": t.customers_per_day[0],
                "startup_cost": t.startup_cost.model_dump() if t.startup_cost else None,
            }
            for key, t in bench.types.items()
        ],
    }


@router.post("/businesses", status_code=201)
def create_business(payload: BusinessCreate, db: Db) -> dict:
    try:
        business = businesses.create_business(db, payload)
    except UnknownBusinessType as error:
        raise HTTPException(422, f"unknown business type: {error}") from error
    except ValidationError as error:
        raise _invalid(error) from error
    return businesses.view(db, business)


@router.get("/businesses/{business_id}")
def get_business(business_id: str, db: Db) -> dict:
    return businesses.view(db, _business(db, business_id))


@router.patch("/businesses/{business_id}/inputs")
def patch_inputs(business_id: str, patch: dict, db: Db) -> dict:
    """Change any part of the inputs; everything is recalculated."""
    business = _business(db, business_id)
    try:
        businesses.update_inputs(db, business, patch)
    except ValidationError as error:
        raise _invalid(error) from error
    return businesses.view(db, business)


@router.get("/businesses/{business_id}/events")
async def business_events(
    business_id: str,
    db: Db,
    after: int = 0,
    last_event_id: Annotated[int | None, Header()] = None,
) -> EventSourceResponse:
    """Live stream of changes. A reconnecting browser sends Last-Event-ID."""
    _business(db, business_id)
    start = last_event_id if last_event_id is not None else after
    return EventSourceResponse(events.stream(business_id, start))


@router.get("/businesses/{business_id}/plan")
def get_plan(business_id: str, db: Db, lang: str | None = None) -> dict:
    """The plan: calculator tables for all sections, plus any checked text."""
    return plans.plan_view(db, _business(db, business_id), lang)


@router.get("/businesses/{business_id}/plan.html", response_class=HTMLResponse)
def get_plan_html(business_id: str, db: Db, lang: str | None = None) -> str:
    return render_html(plans.plan_view(db, _business(db, business_id), lang))


@router.get("/businesses/{business_id}/plan.pdf")
def get_plan_pdf(business_id: str, db: Db, lang: str | None = None) -> Response:
    plan = plans.plan_view(db, _business(db, business_id), lang)
    try:
        pdf = render_pdf(render_html(plan))
    except PdfUnavailable as error:
        raise HTTPException(503, f"PDF is not available on this server: {error}") from error
    name = f"biznes-reja-{plan['language']}.pdf"
    return Response(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{name}"'},
    )


class NarrativeIn(BaseModel):
    markdown: str
    lang: str | None = None


@router.put("/businesses/{business_id}/plan/sections/{section_id}/narrative")
def put_narrative(business_id: str, section_id: str, body: NarrativeIn, db: Db) -> dict:
    """The owner's own text for a section. Its numbers are checked like the AI's."""
    business = _business(db, business_id)
    try:
        result = plans.save_narrative(
            db, business, section_id, body.markdown, body.lang, author="owner"
        )
    except UnknownSection as error:
        raise HTTPException(404, f"unknown section: {error}") from error
    except NumbersRejected as error:
        raise HTTPException(
            422,
            {
                "code": "numbers_not_from_calculations",
                "problems": [p.model_dump() for p in error.result.problems],
            },
        ) from error
    return {"checked": result.checked}


@router.get("/meta/status")
def status() -> dict:
    """Whether the AI is switched on; without it the plan is filled by the example runner."""
    return {"ai_available": runs.ai_available()}


class RunIn(BaseModel):
    lang: str | None = None
    # The worked example replays a recorded real run; False asks for a fresh run instead.
    replay: bool | None = None


@router.post("/businesses/{business_id}/runs", status_code=202)
def start_run(business_id: str, db: Db, body: RunIn | None = None) -> dict:
    """Start writing the plan. Progress arrives on the event stream."""
    business = _business(db, business_id)
    return runs.run_view(
        runs.start_plan_run(
            db, business, body.lang if body else None, replay=body.replay if body else None
        )
    )


@router.get("/businesses/{business_id}/runs/latest")
def latest_run(business_id: str, db: Db, kind: str = "plan") -> dict:
    run = runs.latest_run(db, _business(db, business_id).id, kind)
    return {"run": runs.run_view(run) if run else None}


class ChatIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    lang: str | None = None  # the interface language; the business's language when not given


@router.get("/businesses/{business_id}/chat")
def get_chat(business_id: str, db: Db) -> dict:
    business = _business(db, business_id)
    return {"available": runs.ai_available(), "messages": runs.chat_history(db, business.id)}


@router.post("/businesses/{business_id}/chat", status_code=202)
def post_chat(business_id: str, body: ChatIn, db: Db) -> dict:
    """Send a message to the adviser. The reply arrives on the event stream."""
    business = _business(db, business_id)
    if runs.active_run(db, business.id, "chat"):
        raise HTTPException(409, "the adviser is still answering the previous message")
    try:
        run = runs.start_chat_run(db, business, body.text, lang=body.lang)
    except runs.ChatUnavailable as error:
        raise HTTPException(503, "the adviser chat needs an AI key on the server") from error
    return runs.run_view(run)


def _place_names(place: dict) -> dict[str, str]:
    """A place's name in each language; the Latin Uzbek one where there is no English."""
    return {lang: place.get(f"name_{lang}") or place["name_uz"] for lang in LANGS}


@router.get("/meta/places")
def places() -> dict:
    """Regions and their districts, for the place picker."""
    return {
        "regions": [
            {
                "code": r["code"],
                "names": _place_names(r),
                "districts": [
                    {"code": d["code"], "names": _place_names(d)} for d in r["districts"]
                ],
            }
            for r in list_places()
        ]
    }


@router.get("/meta/map")
def map_meta() -> dict:
    """What the start screen's small map needs before a business exists: whether the map
    data is here, the covered area, and where each Tashkent district opens."""
    geo = geo_places.try_load()
    if geo is None:
        return {"available": False, "city": None, "bounds": None, "area": [], "districts": []}
    lat, lon = geo.city_point()
    names = {d["code"]: _place_names(d) for r in list_places() for d in r["districts"]}
    return {
        "available": True,
        "city": {"lat": lat, "lon": lon},
        "bounds": geo.bbox,
        "area": geo.area,
        "districts": [
            {
                "code": d["soato"],
                "lat": d["lat"],
                "lon": d["lon"],
                # The official names; the map's own name in every language if SIAT has none.
                "names": names.get(d["soato"]) or {lang: d.get("name") or "" for lang in LANGS},
            }
            for d in geo.districts
            if d.get("soato")
        ],
    }


def _kind(type: str, competitors: str | None, complements: str | None) -> TypeProfile:
    """One of our types by key, or a custom kind from its map categories (start screen)."""
    if type == CUSTOM:
        return custom_profile(
            CustomType(
                names={"uz": CUSTOM},
                activity="services",
                competitors=categories((competitors or "").split(",")),
                complements=categories((complements or "").split(",")),
            )
        )
    found = type_profile(type)
    if found is None:
        raise HTTPException(422, f"unknown business type: {type}")
    return found


class ClassifyIn(BaseModel):
    text: str = Field(max_length=400)
    lang: str | None = None


@router.post("/meta/classify-business")
async def classify_business(body: ClassifyIn) -> dict:
    """A kind of business the owner named ("private clinic"): names, activity, the map
    categories of its competitors and of places that bring customers, notes to check, and
    Centrix's line about it. `ok` is false, with a friendly `say`, for a harmful or illegal
    business or text that names none. One model call; answers are cached. No figures."""
    try:
        return await run_in_threadpool(classify.classify_business, body.text, normal(body.lang))
    except classify.ClassifyUnavailable:
        raise HTTPException(503, "the assistant is unavailable") from None


@router.get("/meta/around")
def around(
    type: str,
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    radius: Annotated[int, Query(ge=100, le=2000)] = 500,
    lang: str | None = None,
    detail: bool = False,
    competitors: str | None = None,
    complements: str | None = None,
) -> dict:
    """How many competitors are around a point, for a business not saved yet.

    The count is a minimum from open maps. Nothing is stored. With `detail`, also what the
    map draws: the competitors with their shapes, anchors, residents and the hexagon field.
    `type=custom` takes the kind's map categories as comma-separated `competitors` and
    `complements` (any of the 39 the map has; none is fine).
    """
    kind = _kind(type, competitors, complements)
    geo = geo_places.try_load()
    if geo is None:
        return {"available": False, "covered": None, "radius": radius, "competitors": None}
    if not geo.covered(lat, lon):
        return {"available": True, "covered": False, "radius": radius, "competitors": None}
    result = site_facts.analyse(geo, kind, lat, lon, radius, normal(lang))
    rivals = result["competitors"]
    out: dict = {
        "available": True,
        "covered": True,
        "radius": radius,
        "competitors": {
            "count": rivals["count"],
            "minimum": True,
            "headline": rivals["headline"],
        },
    }
    if kind.custom is not None:
        # False for a kind with no competitor categories on the open map: nothing to count.
        out["competitors_countable"] = bool(kind.competitors)
    if detail:
        # Everything the map draws (the same shapes as GET /businesses/{id}/site).
        out.update(
            point={"lat": lat, "lon": lon},
            competitors=rivals,
            complements=result["complements"],
            residents=result["residents"],
            anchors=result["anchors"],
            hexes=result["hexes"],
            walk=result["walk"],
        )
    return out


@router.get("/meta/suggest")
def suggest_spots(
    type: str,
    district: str | None = None,
    lang: str | None = None,
    competitors: str | None = None,
    complements: str | None = None,
) -> dict:
    """Three spots for an owner without a pin, with their facts.

    With a Tashkent district: three spots in it (`scope: "district"`). With no district, `all`
    or Tashkent city's own code: the three best district top spots across the city
    (`scope: "city"`), each with its district. Elsewhere `available` is false. The figures are
    the site analysis's at each spot (residents and same-type competitors within 500 m); `rule`
    says in words how the spots are chosen and ordered. Nothing is stored. `type=custom` takes
    the kind's map categories as in /meta/around.
    """
    kind = _kind(type, competitors, complements)
    lang = normal(lang)
    city = (district or "").strip() in suggest.CITY_CODES
    geo = geo_places.try_load()
    if geo is None:
        return {
            "available": False,
            "scope": "city" if city else "district",
            "district": None,
            "rule": suggest.rule(lang),
            "spots": [],
        }
    if city:
        out = suggest.suggest_city(geo, kind, lang)
        region = next((r for r in list_places() if r["code"] == suggest.TASHKENT_PREFIX), None)
        name = _place_names(region).get(lang) if region else None
        out["district"] = {"code": suggest.TASHKENT_PREFIX, "name": name}
        return out
    out = suggest.suggest(geo, kind, district, lang)
    names = {d["code"]: _place_names(d) for r in list_places() for d in r["districts"]}
    out["scope"] = "district"
    out["district"] = {"code": district, "name": names.get(district or "", {}).get(lang)}
    return out


@router.post("/preview")
def preview(payload: BusinessCreate) -> dict:
    """The numbers for a business that is not saved yet: shown live on the start screen."""
    try:
        profile, _custom, inputs = businesses.draft_inputs(payload)
    except UnknownBusinessType as error:
        raise HTTPException(422, f"unknown business type: {error}") from error
    except ValidationError as error:
        raise _invalid(error) from error
    return {
        "inputs": inputs.model_dump(mode="json"),
        "results": compute_results(inputs, profile),
    }


@router.get("/businesses/{business_id}/market")
def get_market(business_id: str, db: Db, lang: str | None = None) -> dict:
    """Official statistics for the business's district."""
    return market.snapshot(_business(db, business_id), lang)


Radius = Annotated[int, Query(ge=100, le=2000)]


@router.get("/businesses/{business_id}/site")
def get_site(business_id: str, db: Db, radius: Radius = 500, lang: str | None = None) -> dict:
    """The owner's point on the map and the plain facts around it.

    Counts of competitors and of places that bring customers are minimums from open maps;
    residents within the radius are an estimate. No score and no verdict.
    """
    return site.site_analysis(db, _business(db, business_id), radius, lang)


class PointIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


@router.put("/businesses/{business_id}/site/point")
def put_site_point(
    business_id: str, body: PointIn, db: Db, radius: Radius = 500, lang: str | None = None
) -> dict:
    """Save the owner's point. Answers with the facts around the new point."""
    business = _business(db, business_id)
    try:
        site.set_point(db, business, body.lat, body.lon)
    except site.OutsideArea as error:
        raise HTTPException(
            422, {"code": "outside_area", "message": "the map covers Tashkent only"}
        ) from error
    return site.site_analysis(db, business, radius, lang)


@router.delete("/businesses/{business_id}/site/point")
def delete_site_point(business_id: str, db: Db, lang: str | None = None) -> dict:
    """Forget the owner's point."""
    business = _business(db, business_id)
    site.set_point(db, business, None, None)
    return site.site_analysis(db, business, None, lang)


@router.get("/meta/strings")
def strings() -> dict:
    """The plan's own wording (tax, loan and risk names) so the web app shows the same words.

    Each entry is (uz, ru, en); a wording that has no English yet is sent in Uzbek.
    """
    return {
        lang: {key: words[i] if len(words) > i else words[0] for key, words in STRINGS.items()}
        for i, lang in enumerate(LANGS)
    }


@router.get("/businesses/{business_id}/events/last")
def last_event(business_id: str, db: Db) -> dict:
    """The newest event's id, so a screen can listen only for what happens next."""
    business = _business(db, business_id)
    newest = db.scalar(select(func.max(Event.id)).where(Event.business_id == business.id))
    return {"last_id": newest or 0}


@router.delete("/businesses/{business_id}", status_code=204)
def delete_business(business_id: str, db: Db) -> Response:
    """Delete my data: the business, its numbers, plan and chat."""
    businesses.delete_business(db, _business(db, business_id))
    return Response(status_code=204)
