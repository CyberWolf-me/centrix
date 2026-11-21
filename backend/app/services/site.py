"""The owner's spot on the map: saving it, and the plain facts about what is around it.

`site_analysis` returns the same dictionary as `GET /api/businesses/{id}/site`, so the
adviser can be given it as a tool unchanged.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import Business, Fact
from app.events import publish
from app.lang import LANGS, pick
from app.market import places, site
from app.rules.profile import profile_of
from app.services import plans
from app.services.market import place_codes

TASHKENT_CITY = "1726"
FACT_TAG = "site:"  # the `quote` of facts recorded from the map, followed by the point


class OutsideArea(Exception):
    """The point is outside the area the map data covers."""


def _lang(business: Business, lang: str | None) -> str:
    return lang if lang in LANGS else business.language


def _radius(radius: int | None) -> int:
    if radius is None:
        return site.DEFAULT_RADIUS
    return max(site.MIN_RADIUS, min(site.MAX_RADIUS, int(radius)))


def _start(geo: places.GeoData, business: Business) -> tuple[dict | None, bool]:
    """Where the map opens when no point is set, and whether the place is outside Tashkent."""
    codes = place_codes(business)
    if codes and codes[0] != TASHKENT_CITY:
        return None, True
    if codes and (point := geo.district_point(codes[1])):
        return {"lat": point[0], "lon": point[1], "from": "district"}, False
    lat, lon = geo.city_point()
    return {"lat": lat, "lon": lon, "from": "city"}, False


def site_analysis(
    db: Session,
    business: Business,
    radius: int | None = None,
    lang: str | None = None,
    record: bool = True,
) -> dict:
    """Competitors, places that bring customers and residents around the owner's point.

    Counts are minimums from open maps; residents are an estimate. With `record`, the
    headline figures are kept as sourced facts so the plan text may quote them.
    """
    lang = _lang(business, lang)
    radius = _radius(radius)
    profile = profile_of(business)
    point = (
        {"lat": business.lat, "lon": business.lon}
        if business.lat is not None and business.lon is not None
        else None
    )
    out: dict = {
        "status": "no_data",
        "available": False,
        "covered": None,
        "point": point,
        "start": point and {**point, "from": "point"},
        "bounds": None,
        "radius": radius,
        "radii": list(site.RADII),
        "business_type": business.business_type,
        # False for a kind with no competitor categories on the open map: nothing to count.
        "competitors_countable": bool(profile and profile.competitors),
        "competitors": None,
        "complements": None,
        "residents": None,
        # For the map: places that bring people (letter badges), residents per hexagon,
        # and the walking rings. Empty until a covered point is set.
        "anchors": None,
        "hexes": None,
        "walk": None,
        "sources": [],
        "attribution": site.attribution(),
        "data_date": None,
        "caveats": [],
    }
    geo = places.try_load()
    if geo is None:
        return out

    out.update(
        available=True,
        bounds=geo.bbox,
        sources=site.sources(geo),
        data_date=site.data_date(geo),
    )
    if point is None:
        start, outside = _start(geo, business)
        out.update(
            status="outside" if outside else "no_point",
            covered=not outside,
            start=start,
            caveats=site.caveats(geo, lang),
        )
        return out

    if not geo.covered(point["lat"], point["lon"]):
        out.update(status="outside", covered=False, caveats=site.caveats(geo, lang))
        return out

    result = site.analyse(geo, profile, point["lat"], point["lon"], radius, lang)
    out.update(
        status="ok",
        covered=True,
        competitors=result["competitors"],
        complements=result["complements"],
        residents=result["residents"],
        anchors=result["anchors"],
        hexes=result["hexes"],
        walk=result["walk"],
        caveats=site.caveats(geo, lang, result["unnamed"]),
    )
    if record:
        # The facts go into the plan, so they are in the business's language, not the page's.
        record_site(db, business, out, business.language)
    return out


def _fact_labels(lang: str, radius: int) -> tuple[str, str]:
    if lang == "ru":
        return (
            f"Конкуренты в радиусе {radius} м от выбранной точки (не меньше, по открытым картам)",
            f"Жители в радиусе {radius} м от выбранной точки (оценка WorldPop и stat.uz)",
        )
    if lang == "en":
        return (
            f"Competitors within {radius} m of the chosen spot (at least, from open maps)",
            f"Residents within {radius} m of the chosen spot (WorldPop and stat.uz estimate)",
        )
    return (
        f"Tanlangan nuqtadan {radius} m ichidagi raqobatchilar (kamida, ochiq xaritalar bo'yicha)",
        f"Tanlangan nuqtadan {radius} m ichida yashovchilar (WorldPop va stat.uz bahosi)",
    )


def record_site(
    db: Session, business: Business, result: dict, lang: str, relabel: bool = False
) -> None:
    """Keep the headline figures as sourced facts, for the current point only.

    The labels are in `lang`. Facts carry no language of their own, so figures already recorded
    for this point keep their labels unless `relabel` (a plan run in another language asks for
    it); opening the map in another language does not change the plan's facts."""
    point = result["point"]
    tag = f"{FACT_TAG}{point['lat']:.5f},{point['lon']:.5f}"
    # Facts about an earlier point no longer describe this business.
    db.execute(
        delete(Fact).where(
            Fact.business_id == business.id,
            Fact.quote.startswith(FACT_TAG),
            Fact.quote != tag,
        )
    )
    competitors_label, residents_label = _fact_labels(lang, result["radius"])
    current = sorted([result["competitors"]["count"], result["residents"]["count"]])
    # Figures for this point and radius (labels name the radius in every language).
    same = [
        fact
        for fact in db.scalars(
            select(Fact).where(Fact.business_id == business.id, Fact.quote == tag)
        )
        if f" {result['radius']} " in f" {fact.label} "
    ]
    if not relabel and sorted(f.value for f in same) == current:
        return
    # The same figures recorded earlier in another language are replaced.
    stale = [f.id for f in same if f.label not in (competitors_label, residents_label)]
    if stale:
        db.execute(delete(Fact).where(Fact.id.in_(stale)))
    db.commit()
    known = {
        fact.label: fact.value
        for fact in db.scalars(
            select(Fact).where(Fact.business_id == business.id, Fact.quote == tag)
        )
    }
    date = result["data_date"] or ""
    osm = (
        f"https://www.openstreetmap.org/?mlat={point['lat']:.5f}&mlon={point['lon']:.5f}"
        f"#map=16/{point['lat']:.5f}/{point['lon']:.5f}"
    )
    figures = [
        (
            competitors_label,
            result["competitors"]["count"],
            pick(lang, "ta", "шт.", "places"),
            osm,
            f"OpenStreetMap, Overture Maps, Foursquare OS Places ({date})",
        ),
        (
            residents_label,
            result["residents"]["count"],
            pick(lang, "kishi", "чел.", "people"),
            "https://www.worldpop.org/",
            f"WorldPop 2026, stat.uz ({result['residents']['reference_date'] or ''})",
        ),
    ]
    for label, value, unit, url, title in figures:
        if label in known:
            if known[label] == value:
                continue
            # Same point and radius, but the data has changed since: keep only the new figure.
            db.execute(
                delete(Fact).where(
                    Fact.business_id == business.id, Fact.quote == tag, Fact.label == label
                )
            )
        plans.record_fact(
            db,
            business,
            label=label,
            value=value,
            unit=unit,
            source_url=url,
            source_title=title,
            quote=tag,
        )


def set_point(db: Session, business: Business, lat: float | None, lon: float | None) -> None:
    """Save (or with None, clear) the owner's point, and tell the browser."""
    if lat is not None and lon is not None:
        geo = places.try_load()
        # Without the map data we cannot check the point; it is kept and checked later.
        if geo is not None and not geo.covered(lat, lon):
            raise OutsideArea(f"{lat}, {lon}")
        business.lat, business.lon = round(lat, 6), round(lon, 6)
    else:
        business.lat = business.lon = None
        db.execute(
            delete(Fact).where(Fact.business_id == business.id, Fact.quote.startswith(FACT_TAG))
        )
    publish(db, business.id, "site.updated", {"lat": business.lat, "lon": business.lon})
    db.commit()
