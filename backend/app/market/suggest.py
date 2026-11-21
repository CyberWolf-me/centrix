"""Spots worth a look in a Tashkent district, for an owner who has not dropped a pin yet.

Plain facts and one stated rule, no score. Candidate points lie on a grid of about 200 m
inside the district's outline; points with almost nobody living around are skipped. For each
point the figures are the ones the site analysis gives there (residents and same-type
competitors within 500 m), so a spot the owner picks shows the same numbers in the report.

The rule, in two steps:

1. Foot traffic. A spot needs at least K places that bring people within 500 m (metro,
   bazaar, school, university, offices, clinic, mosque...) and a metro station or bazaar within
   800 m. K is the district's 75th percentile of that count over the candidate points, and at
   least 3. If fewer than three spots pass, the 800 m condition is dropped first, then K is
   lowered one by one. The K used and whether the 800 m condition held are in the answer.
2. Order. Among the spots that pass: most residents per competitor, residents / (competitors
   + 1), with the residents as shown (rounded like everywhere else). On a tie the spot nearer a
   place that brings people comes first. The chosen spots are at least 600 m apart.

Bazaars that are clearly not food or general markets (building materials, metal, timber,
dishes, flowers, stationery, car or bird markets: told by their names) do not count as places
that bring people here: their customers come by car for one errand, not on foot past a shop.

The district outlines (`tashkent_districts.json`) are OpenStreetMap's administrative
boundaries, simplified to about 30 m, keyed by SOATO code.

Across the whole city (no district chosen): each district's best spot by its own rule (its own
K and hub condition), then the three of those with the most residents per competitor, with the
same tie-break, at least 600 m apart. The candidate points do not depend on the business type
but take tens of seconds for all twelve districts, so they are worked out once and kept on disk
(`warm`); the server gets them ready in the background when it starts.
"""

from __future__ import annotations

import hashlib
import json
import math
import threading
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import DATA_DIR
from app.lang import pick
from app.market import site
from app.market.places import METRES_PER_DEGREE, Anchor, GeoData, _inside, distance_m
from app.market.siat import list_places
from app.rules import BusinessType

OUTLINES_FILE = Path(__file__).with_name("tashkent_districts.json")
CACHE_FILE = DATA_DIR / "suggest-candidates.json"
CACHE_VERSION = 1
TASHKENT_PREFIX = "1726"
CITY_CODES = ("", "all", TASHKENT_PREFIX)  # a district parameter that means the whole city
DISTRICT_N = 3  # spots a district's suggestions show; the first one stands for the district
GRID_M = 200
RADIUS_M = site.DEFAULT_RADIUS  # 500 m: the radius the report and the plan quote
MIN_RESIDENTS = 500  # within RADIUS_M; below it the point is fields, rails or industry
MIN_APART_M = 600
HUB_KINDS = ("metro", "bazaar")
HUB_M = 800  # a metro station or bazaar this close counts as "nearby"
NEAREST_REACH_M = 3000  # how far to look for the nearest metro or bazaar shown on a card
MIN_K = 3  # places that bring people within RADIUS_M, at the least
K_PERCENTILE = 0.75
ANCHORS_LISTED = 5  # anchors named per spot; `anchor_count` has them all

# Name fragments of bazaars that are not food or general markets (lower case, any language).
NOT_FOOT_TRAFFIC_BAZAARS = (
    "строит",
    "сторит",  # a common misspelling of "строит" in the map data
    "стройм",
    "qurilish",
    "металл",
    "metall",
    "скобян",
    "тахта",
    "taxta",
    "пиломат",
    "деревян",
    "кован",
    "автобарахол",
    "канцеляр",
    "посуд",
    "chinni",
    "цветочн",
    "птичий",
    "техно",
    "texno",
    "fleshka",
    "реконструкц",
)

FILTER_HUB: tuple[str, str, str] = (
    (
        "Faqat {radius} m ichida odam olib keladigan kamida {k} ta joy va {hub} m ichida "
        "metro yoki bozor bor nuqtalar."
    ),
    (
        "Только точки, где в радиусе {radius} м не меньше {k} мест, привлекающих людей, "
        "а в {hub} м есть метро или базар."
    ),
    (
        "Only spots with at least {k} places that bring people within {radius} m and a metro "
        "or bazaar within {hub} m."
    ),
)
FILTER: tuple[str, str, str] = (
    "Faqat {radius} m ichida odam olib keladigan kamida {k} ta joy bor nuqtalar.",
    "Только точки, где в радиусе {radius} м не меньше {k} мест, привлекающих людей.",
    "Only spots with at least {k} places that bring people within {radius} m.",
)
ORDER_AFTER: tuple[str, str, str] = (
    (
        "Ular orasida: {radius} m ichidagi har bir raqobatchiga eng ko‘p aholi, ya’ni "
        "aholi ÷ (raqobatchilar + 1); teng bo‘lsa, odam olib keladigan joyga yaqinrog‘i "
        "oldinda. Nuqtalar bir-biridan kamida {apart} m uzoqda."
    ),
    (
        "Среди них: больше всего жителей на одного конкурента в радиусе {radius} м, то есть "
        "жители ÷ (конкуренты + 1); при равенстве выше точка, которая ближе к месту, "
        "привлекающему людей. Точки не ближе {apart} м друг к другу."
    ),
    (
        "Among them: most residents per competitor within {radius} m, that is residents ÷ "
        "(competitors + 1); on a tie, the spot nearer a place that brings people comes first. "
        "Spots are at least {apart} m apart."
    ),
)
ORDER_ONLY: tuple[str, str, str] = (
    (
        "Tartib: {radius} m ichidagi har bir raqobatchiga eng ko‘p aholi, ya’ni "
        "aholi ÷ (raqobatchilar + 1). Teng bo‘lsa, odam olib keladigan joyga yaqinrog‘i "
        "oldinda. Nuqtalar bir-biridan kamida {apart} m uzoqda."
    ),
    (
        "Порядок: больше всего жителей на одного конкурента в радиусе {radius} м, то есть "
        "жители ÷ (конкуренты + 1). При равенстве выше точка, которая ближе к месту, "
        "привлекающему людей. Точки не ближе {apart} м друг к другу."
    ),
    (
        "Order: most residents per competitor within {radius} m, that is residents ÷ "
        "(competitors + 1). On a tie, the spot nearer a place that brings people comes first. "
        "Spots are at least {apart} m apart."
    ),
)
CITY_RULE: tuple[str, str, str] = (
    (
        "Har bir tumandan bitta eng yaxshi nuqta, tumandagi qoida bo‘yicha: {radius} m ichida "
        "odam olib keladigan kamida K ta joy (K — tumanning 75-persentili, kamida {min_k}) va "
        "{hub} m ichida metro yoki bozor; bunday nuqta kam bo‘lsa, shartlar bosqichma-bosqich "
        "yumshatiladi. Keyin ulardan har bir raqobatchiga eng ko‘p aholi to‘g‘ri keladigan "
        "uchtasi, ya’ni aholi ÷ (raqobatchilar + 1); teng bo‘lsa, odam olib keladigan joyga "
        "yaqinrog‘i oldinda. Nuqtalar bir-biridan kamida {apart} m uzoqda."
    ),
    (
        "Лучшая точка в каждом районе по тому же правилу, что и для района: в радиусе {radius} м "
        "не меньше K мест, привлекающих людей (K — 75-й перцентиль района, не меньше {min_k}), "
        "и метро или базар в {hub} м; если таких точек мало, условия смягчаются по шагам. Затем "
        "из них три с наибольшим числом жителей на одного конкурента, то есть жители ÷ "
        "(конкуренты + 1); при равенстве выше точка, которая ближе к месту, привлекающему людей. "
        "Точки не ближе {apart} м друг к другу."
    ),
    (
        "The best spot in each district by the same rule as for a district: at least K places "
        "that bring people within {radius} m (K is the district's 75th percentile, at least "
        "{min_k}) and a metro or bazaar within {hub} m, relaxed step by step where too few spots "
        "pass. Then the three of those with the most residents per competitor, that is residents "
        "÷ (competitors + 1); on a tie, the spot nearer a place that brings people comes first. "
        "Spots are at least {apart} m apart."
    ),
)


@dataclass(frozen=True, slots=True)
class Candidate:
    lat: float
    lon: float
    residents: int  # as shown: rounded like the site analysis rounds them
    anchors: tuple[tuple[Anchor, float], ...]  # places that bring people within RADIUS_M
    hub_m: float | None  # the nearest metro or (food or general) bazaar within HUB_M


@dataclass(frozen=True, slots=True)
class Ranked:
    picks: list[tuple[Candidate, int, tuple[Anchor, float] | None]]  # spot, rivals, nearest
    min_anchors: int  # K as used, after any relaxing
    hub: bool  # whether the HUB_M condition held


@dataclass(frozen=True, slots=True)
class CityPick:
    """A district's top spot, exactly as that district's own suggestions show it first."""

    code: str
    spot: Candidate
    rivals: int
    nearest: tuple[Anchor, float] | None
    min_anchors: int  # the district's K, after any relaxing
    hub: bool  # whether the district's HUB_M condition held


@lru_cache(maxsize=1)
def outlines() -> dict[str, dict]:
    """District outlines by SOATO code: {"name", "shells": [ring], "holes": [ring]}."""
    try:
        return json.loads(OUTLINES_FILE.read_text(encoding="utf-8"))["districts"]
    except (OSError, ValueError, KeyError):
        return {}


def inside_district(code: str, lat: float, lon: float) -> bool:
    shape = outlines().get(code)
    if shape is None:
        return False
    if not any(_inside(lat, lon, ring) for ring in shape["shells"]):
        return False
    return not any(_inside(lat, lon, ring) for ring in shape.get("holes", ()))


def draws_people(anchor: Anchor) -> bool:
    """Whether a place counts as bringing people past a shop: every kind on the map, except
    bazaars whose name says they sell building materials, metal, dishes and the like."""
    if anchor.kind not in site.ANCHOR_KINDS:
        return False
    if anchor.kind != "bazaar":
        return True
    names = " ".join(n for n in (anchor.name, anchor.name_uz, anchor.name_ru) if n).lower()
    return not any(fragment in names for fragment in NOT_FOOT_TRAFFIC_BAZAARS)


def _grid(code: str) -> list[tuple[float, float]]:
    """Points about GRID_M apart that lie inside the district."""
    shells = outlines()[code]["shells"]
    lons = [p[0] for ring in shells for p in ring]
    lats = [p[1] for ring in shells for p in ring]
    step_lat = GRID_M / METRES_PER_DEGREE
    step_lon = GRID_M / (METRES_PER_DEGREE * math.cos(math.radians(sum(lats) / len(lats))))
    points = []
    rows = int((max(lats) - min(lats)) / step_lat) + 1
    cols = int((max(lons) - min(lons)) / step_lon) + 1
    for i in range(rows + 1):
        lat = round(min(lats) + (i + 0.5) * step_lat, 6)
        for j in range(cols + 1):
            lon = round(min(lons) + (j + 0.5) * step_lon, 6)
            if inside_district(code, lat, lon):
                points.append((lat, lon))
    return points


_candidates: dict[tuple[int, str], list[Candidate]] = {}
_ranked: dict[tuple[int, str, str, int], Ranked] = {}
_city: dict[tuple[int, str, int], list[CityPick]] = {}
_warm_lock = threading.Lock()


def candidates(geo: GeoData, code: str) -> list[Candidate]:
    """The district's grid points with people around them; the same for every business type."""
    key = (id(geo), code)
    if key not in _candidates:
        out = []
        for lat, lon in _grid(code):
            if not geo.covered(lat, lon):
                continue
            residents = site.round_people(geo.residents_within(lat, lon, RADIUS_M))
            if residents < MIN_RESIDENTS:
                continue
            around = [(a, d) for a, d in geo.anchors_near(lat, lon, HUB_M) if draws_people(a)]
            listed = tuple((a, d) for a, d in around if d <= RADIUS_M)
            hub = next((d for a, d in around if a.kind in HUB_KINDS), None)
            out.append(Candidate(lat, lon, residents, listed, hub))
        _candidates[key] = out
    return _candidates[key]


def tashkent_codes(geo: GeoData) -> list[str]:
    """The Tashkent districts with an outline and a map point, in a fixed order."""
    return sorted(
        code
        for code in outlines()
        if code.startswith(TASHKENT_PREFIX) and geo.district_point(code) is not None
    )


def _fingerprint(geo: GeoData) -> str:
    """Changes when the map data, the outlines or the way candidates are made change."""
    try:
        shapes = hashlib.sha256(OUTLINES_FILE.read_bytes()).hexdigest()
    except OSError:
        shapes = ""
    parts = [
        CACHE_VERSION,
        GRID_M,
        RADIUS_M,
        MIN_RESIDENTS,
        HUB_M,
        HUB_KINDS,
        NOT_FOOT_TRAFFIC_BAZAARS,
        sorted(site.ANCHOR_KINDS),
        len(geo.places),
        len(geo.people),
        len(geo.anchors),
        round(sum(p[2] for p in geo.people)),
        geo.bbox,
        shapes,
    ]
    return hashlib.sha256(json.dumps(parts, default=str).encode()).hexdigest()[:20]


def _read_cache(geo: GeoData) -> dict[str, list[Candidate]]:
    try:
        stored = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        if stored.get("fingerprint") != _fingerprint(geo):
            return {}
        anchors = geo.anchors
        return {
            code: [
                Candidate(lat, lon, residents, tuple((anchors[i], d) for i, d in near), hub)
                for lat, lon, residents, near, hub in points
            ]
            for code, points in stored["districts"].items()
        }
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return {}


def _write_cache(geo: GeoData, codes: list[str]) -> None:
    index = {id(a): i for i, a in enumerate(geo.anchors)}
    districts = {
        code: [
            [c.lat, c.lon, c.residents, [[index[id(a)], d] for a, d in c.anchors], c.hub_m]
            for c in _candidates[(id(geo), code)]
        ]
        for code in codes
    }
    body = json.dumps({"fingerprint": _fingerprint(geo), "districts": districts})
    try:
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        part = CACHE_FILE.with_suffix(".part")
        part.write_text(body, encoding="utf-8")
        part.replace(CACHE_FILE)
    except OSError:
        pass  # still kept in memory; worked out again after a restart


def warm(geo: GeoData) -> None:
    """Candidates for every Tashkent district: read from the file on disk when it matches the
    data, else worked out once (tens of seconds) and written there for the next start."""
    with _warm_lock:
        codes = tashkent_codes(geo)
        if all((id(geo), code) in _candidates for code in codes):
            return
        stored = _read_cache(geo)
        for code in codes:
            if (id(geo), code) not in _candidates and code in stored:
                _candidates[(id(geo), code)] = stored[code]
        if set(codes) <= set(stored):
            return
        for code in codes:
            candidates(geo, code)
        _write_cache(geo, codes)


def warm_in_background() -> None:
    """For the server's start: read the map data, then get the candidates ready."""
    from app.market import places

    geo = places.try_load()
    if geo is not None:
        warm(geo)


def district_k(points: list[Candidate]) -> int:
    """K: the 75th percentile of places that bring people per candidate point, at least 3."""
    counts = sorted(len(c.anchors) for c in points)
    if not counts:
        return MIN_K
    return max(MIN_K, counts[math.ceil(K_PERCENTILE * len(counts)) - 1])


def steps(k: int) -> list[tuple[int, bool]]:
    """The conditions tried in turn: K with a hub nearby, K alone, then K lowered one by one."""
    return [(k, True), (k, False), *((j, False) for j in range(k - 1, -1, -1))]


def nearest_hub(geo: GeoData, lat: float, lon: float) -> tuple[Anchor, float] | None:
    """The nearest metro station or (food or general) bazaar within NEAREST_REACH_M."""
    found = geo.anchors_near(lat, lon, NEAREST_REACH_M)
    return next(((a, d) for a, d in found if a.kind in HUB_KINDS and draws_people(a)), None)


def _pick(scored: list[tuple], n: int) -> list[tuple[Candidate, int]]:
    chosen: list[tuple[Candidate, int]] = []
    for *_, c, rivals in scored:
        if all(distance_m(c.lat, c.lon, o.lat, o.lon) >= MIN_APART_M for o, _ in chosen):
            chosen.append((c, rivals))
            if len(chosen) == n:
                break
    return chosen


def ranked(geo: GeoData, business_type: str | BusinessType, code: str, n: int) -> Ranked:
    """The top n spots by the rule, with their competitor counts and the conditions used.

    `business_type` is a type key or a resolved profile; only its competitor categories count.
    """
    competitor_cats, _ = site.business_categories(business_type)
    key = (id(geo), tuple(competitor_cats), code, n)
    if key not in _ranked:
        points = candidates(geo, code)
        scored = []
        for c in points:
            rivals = len(geo.nearby(c.lat, c.lon, RADIUS_M, competitor_cats))
            scored.append((*_order(c, rivals), c, rivals))
        scored.sort(key=lambda row: row[:4])
        chosen: list[tuple[Candidate, int]] = []
        k, hub = district_k(points), True
        for k, hub in steps(district_k(points)):
            passing = [
                row
                for row in scored
                if len(row[4].anchors) >= k and (not hub or row[4].hub_m is not None)
            ]
            chosen = _pick(passing, n)
            if len(chosen) == n:
                break
        picks = [(c, rivals, nearest_hub(geo, c.lat, c.lon)) for c, rivals in chosen]
        _ranked[key] = Ranked(picks, k, hub)
    return _ranked[key]


def _order(c: Candidate, rivals: int) -> tuple:
    """Most residents per competitor first; on a tie, the spot nearer a place that brings people."""
    closest = c.anchors[0][1] if c.anchors else math.inf
    return (-c.residents / (rivals + 1), closest, c.lat, c.lon)


def city_ranked(geo: GeoData, business_type: str | BusinessType, n: int = 3) -> list[CityPick]:
    """Each district's top spot (by its own rule), then the best n of them by the same order."""
    key = (id(geo), tuple(site.business_categories(business_type)[0]), n)
    if key not in _city:
        warm(geo)
        best = []
        for code in tashkent_codes(geo):
            result = ranked(geo, business_type, code, DISTRICT_N)
            if result.picks:
                c, rivals, hub = result.picks[0]
                best.append(CityPick(code, c, rivals, hub, result.min_anchors, result.hub))
        best.sort(key=lambda p: _order(p.spot, p.rivals))
        chosen: list[CityPick] = []
        for p in best:
            if all(
                distance_m(p.spot.lat, p.spot.lon, o.spot.lat, o.spot.lon) >= MIN_APART_M
                for o in chosen
            ):
                chosen.append(p)
                if len(chosen) == n:
                    break
        _city[key] = chosen
    return _city[key]


def _anchor(anchor: Anchor, d: float, lang: str) -> dict:
    return {
        "kind": anchor.kind,
        "letter": site.ANCHOR_KINDS[anchor.kind][0],
        "kind_name": site.anchor_name(anchor.kind, lang),
        "name": anchor.label(lang),
        "distance_m": round(d),
    }


def rule(lang: str, k: int = 0, hub: bool = False) -> str:
    """The rule in a sentence or two, with the K and the hub condition actually used."""
    params = {"radius": RADIUS_M, "apart": MIN_APART_M, "k": k, "hub": HUB_M}
    if k <= 0 and not hub:
        return pick(lang, *ORDER_ONLY).format(**params)
    first = pick(lang, *(FILTER_HUB if hub else FILTER))
    return f"{first} {pick(lang, *ORDER_AFTER)}".format(**params)


def city_rule(lang: str) -> str:
    return pick(lang, *CITY_RULE).format(radius=RADIUS_M, apart=MIN_APART_M, min_k=MIN_K, hub=HUB_M)


def _spot(c: Candidate, rivals: int, hub: tuple[Anchor, float] | None, lang: str) -> dict:
    return {
        "lat": c.lat,
        "lon": c.lon,
        "radius_m": RADIUS_M,
        "residents": c.residents,
        "competitors": rivals,
        "anchor_count": len(c.anchors),
        "anchors": [_anchor(a, d, lang) for a, d in c.anchors[:ANCHORS_LISTED]],
        "nearest": _anchor(*hub, lang) if hub else None,
    }


def district_names(lang: str) -> dict[str, str]:
    """Tashkent district names in the language, by SOATO code."""
    return {
        d["code"]: d.get(f"name_{lang}") or d["name_uz"]
        for r in list_places()
        if r["code"] == TASHKENT_PREFIX
        for d in r["districts"]
    }


def suggest_city(geo: GeoData, business_type: str | BusinessType, lang: str, n: int = 3) -> dict:
    """Up to n spots across Tashkent, at most one per district, best first by the stated rule.

    Each spot is its district's top spot exactly as that district's suggestions give it, with
    the district's code and name, and the K and hub condition that district used.
    """
    picks = city_ranked(geo, business_type, n)
    names = district_names(lang)
    spots = [
        {
            **_spot(p.spot, p.rivals, p.nearest, lang),
            "district": {"code": p.code, "name": names.get(p.code)},
            "min_anchors": p.min_anchors,
            "hub_within_m": HUB_M if p.hub else None,
        }
        for p in picks
    ]
    return {
        "available": bool(spots),
        "scope": "city",
        "rule": city_rule(lang),
        "min_anchors": None,  # each district has its own K: see the spots
        "hub_within_m": HUB_M if spots and all(p.hub for p in picks) else None,
        "spots": spots,
    }


def suggest(
    geo: GeoData,
    business_type: str | BusinessType,
    district_code: str | None,
    lang: str,
    n: int = 3,
):
    """Up to n spots in a Tashkent district, best first by the stated rule.

    `available` is False for a district outside Tashkent, one without an outline or map
    point, or when no point of the district has people around it.
    """
    out: dict = {
        "available": False,
        "district": district_code,
        "rule": rule(lang),
        "min_anchors": None,
        "hub_within_m": None,
        "spots": [],
    }
    code = district_code or ""
    if (
        not code.startswith(TASHKENT_PREFIX)
        or code not in outlines()
        or geo.district_point(code) is None
    ):
        return out
    result = ranked(geo, business_type, code, n)
    spots = [_spot(c, rivals, hub, lang) for c, rivals, hub in result.picks]
    out.update(
        available=bool(spots),
        rule=rule(lang, result.min_anchors, result.hub),
        min_anchors=result.min_anchors,
        hub_within_m=HUB_M if result.hub else None,
        spots=spots,
    )
    return out
