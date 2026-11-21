"""What is around the owner's chosen spot: competitors, places that bring customers, people.

Plain facts only. The counts come from open maps, which miss places, so every count is a
minimum ("at least N"). Unnamed places are counted and shown as unnamed. There is no score,
no verdict on the location and no sales forecast: the owner and the bank draw conclusions.
"""

from __future__ import annotations

import re

from app.lang import pick
from app.market.places import HEX_ORIGIN, GeoData, Nearby
from app.rules import BusinessType
from app.rules.profile import profile_of, resolve

RADII = (300, 500, 1000)
DEFAULT_RADIUS = 500  # also the radius the business plan quotes
MIN_RADIUS, MAX_RADIUS = 100, 2000
NEAREST_LIMIT = 200  # competitors listed with names; the count is never cut

# Category names, (Uzbek, Russian, English), as a person would say them.
CATEGORY_NAMES: dict[str, tuple[str, str, str]] = {
    "bakery": ("novvoyxona", "пекарня", "bakery"),
    "bank_branch": ("bank filiali", "отделение банка", "bank branch"),
    "barber": ("sartaroshxona", "парикмахерская", "barbershop"),
    "beauty_salon": ("go‘zallik saloni", "салон красоты", "beauty salon"),
    "books": ("kitob do‘koni", "книжный магазин", "bookshop"),
    "butcher": ("go‘sht do‘koni", "мясная лавка", "butcher"),
    "cafe": ("kafe", "кафе", "café"),
    "canteen": ("oshxona", "столовая", "canteen"),
    "car_parts": ("avtoehtiyot qismlar", "автозапчасти", "car parts"),
    "car_service": ("avtoservis", "автосервис", "car service"),
    "car_wash": ("avtomoyka", "автомойка", "car wash"),
    "clinic": ("klinika", "клиника", "clinic"),
    "clothing": ("kiyim do‘koni", "магазин одежды", "clothes shop"),
    "coffee_shop": ("qahvaxona", "кофейня", "coffee shop"),
    "confectionery": ("qandolatchilik do‘koni", "кондитерская", "confectionery"),
    "copy_center": ("nusxa ko‘chirish markazi", "копицентр", "copy centre"),
    "cosmetics": ("kosmetika do‘koni", "магазин косметики", "cosmetics shop"),
    "coworking": ("kovorking", "коворкинг", "coworking"),
    "dentist": ("stomatologiya", "стоматология", "dentist"),
    "dessert_shop": ("shirinliklar kafesi", "десертная", "dessert café"),
    "diagnostics_lab": ("laboratoriya", "лаборатория", "laboratory"),
    "electronics": ("elektronika do‘koni", "магазин электроники", "electronics shop"),
    "fast_food": ("fast-fud", "фастфуд", "fast food"),
    "fitness": ("fitnes zal", "фитнес-клуб", "gym"),
    "fuel_station": ("yoqilg‘i quyish shoxobchasi", "АЗС", "petrol station"),
    "gaming_club": ("kompyuter klubi", "компьютерный клуб", "gaming club"),
    "grocery": ("oziq-ovqat do‘koni", "продуктовый магазин", "grocery shop"),
    "hardware": (
        "xo‘jalik va qurilish mollari",
        "хозтовары и стройматериалы",
        "hardware and building supplies",
    ),
    "kids_club": ("bolalar klubi", "детский клуб", "kids' club"),
    "kids_goods": ("bolalar mollari do‘koni", "детские товары", "children's goods shop"),
    "pharmacy": ("dorixona", "аптека", "pharmacy"),
    "phone_repair": ("telefon ta’mirlash", "ремонт телефонов", "phone repair"),
    "phone_shop": ("telefon do‘koni", "магазин телефонов", "phone shop"),
    "produce": ("meva-sabzavot do‘koni", "овощи и фрукты", "fruit and vegetable shop"),
    "stationery": ("kanselyariya do‘koni", "канцтовары", "stationery shop"),
    "supermarket": ("supermarket", "супермаркет", "supermarket"),
    "tea_house": ("choyxona", "чайхана", "teahouse"),
    "tire_service": ("shinomontaj", "шиномонтаж", "tyre service"),
    "tutoring_center": ("o‘quv markazi", "учебный центр", "tutoring centre"),
}

# Competitors are drawn in one colour, a shape per category (in the business's own order).
SHAPES = ("circle", "square", "triangle", "diamond")

# Places that bring people past a shop, drawn as small ink badges with a letter.
# key: (letter, (Uzbek, Russian, English)). The order is the legend's order.
ANCHOR_KINDS: dict[str, tuple[str, tuple[str, str, str]]] = {
    "metro": ("M", ("metro bekati", "станция метро", "metro station")),
    "bazaar": ("B", ("bozor", "базар", "bazaar")),
    "school": ("S", ("maktab", "школа", "school")),
    "university": ("U", ("oliygoh yoki kollej", "вуз или колледж", "university or college")),
    "offices": ("O", ("idoralar", "офисы и ведомства", "offices")),
    "clinic": ("+", ("klinika yoki shifoxona", "клиника или больница", "clinic or hospital")),
    "mosque": ("Q", ("masjid", "мечеть", "mosque")),
    "kindergarten": ("K", ("bolalar bog‘chasi", "детский сад", "kindergarten")),
    "mall": ("T", ("savdo markazi", "торговый центр", "shopping centre")),
    "bus": ("A", ("avtobus bekati", "автовокзал", "bus station")),
    "park": ("P", ("park yoki stadion", "парк или стадион", "park or stadium")),
}
ANCHOR_LIMIT = 80  # anchors listed with names; the counts are never cut
HEX_SIZE_M = 75  # the map's hexagons: centre to corner
HEX_MIN_RADIUS_M = 900  # the hexagon field reaches at least the 10-minute walk
WALK_M_PER_MIN = 80  # an unhurried walk: the map's 5- and 10-minute rings
WALK_MINUTES = (5, 10)

SOURCES = {
    "osm": {
        "title": "OpenStreetMap",
        "licence": "ODbL 1.0",
        "url": "https://www.openstreetmap.org/copyright",
        "credit": "© OpenStreetMap contributors",
    },
    "overture_places": {
        "title": "Overture Maps Places",
        "licence": "CDLA Permissive 2.0",
        "url": "https://docs.overturemaps.org/attribution/",
        "credit": "© Overture Maps Foundation",
    },
    "fsq_os_places": {
        "title": "Foursquare OS Places",
        "licence": "Apache 2.0",
        "url": "https://opensource.foursquare.com/os-places/",
        "credit": "Foursquare OS Places",
    },
    "worldpop_2026": {
        "title": "WorldPop 2026 (R2025A, 100 m)",
        "licence": "CC BY 4.0",
        "url": "https://www.worldpop.org/",
        "credit": "WorldPop",
    },
    "stat_uz_district_population": {
        "title": "stat.uz",
        "licence": None,
        "url": "https://stat.uz",
        "credit": "stat.uz",
    },
}
BASEMAP_CREDIT = "Protomaps"
PLACE_SOURCES = ("osm", "overture_places", "fsq_os_places")

TEXT: dict[str, tuple[str, str, str]] = {
    "competitors_headline": (
        "{radius} m ichida kamida {n} ta raqobatchi",
        "Конкурентов в радиусе {radius} м: не меньше {n}",
        "Competitors within {radius} m: at least {n}",
    ),
    "complements_headline": (
        "{radius} m ichida mijoz olib keladigan kamida {n} ta joy",
        "Мест, которые приводят клиентов, в радиусе {radius} м: не меньше {n}",
        "Places that bring customers within {radius} m: at least {n}",
    ),
    "residents_headline": (
        "{radius} m ichida taxminan {n} kishi yashaydi",
        "Жителей в радиусе {radius} м: около {n}",
        "People living within {radius} m: about {n}",
    ),
    "caveat.minimum": (
        (
            "Joylar ochiq xaritalardan olingan (OpenStreetMap, Overture Maps, Foursquare). "
            "Xaritaga tushmagan do‘konlar ham bor, ayniqsa kichik va peshtaxtasizlari, shuning uchun "
            "haqiqiy son bundan ko‘p bo‘lishi mumkin: bu eng kamida."
        ),
        (
            "Места взяты из открытых карт (OpenStreetMap, Overture Maps, Foursquare). Часть точек, "
            "особенно маленьких и без вывески, на карты не попала, поэтому на деле их может быть "
            "больше: это минимум."
        ),
        (
            "The places come from open maps (OpenStreetMap, Overture Maps, Foursquare). Some shops "
            "are not on the maps, especially small ones without a sign, so the real number may be "
            "higher: this is a minimum."
        ),
    ),
    "caveat.unnamed": (
        "{n} tasining nomi xaritada yozilmagan: ular sanalgan, lekin nomsiz ko‘rsatilgan.",
        "У {n} из них на карте нет названия: они посчитаны, но показаны без имени.",
        "{n} of them have no name on the map: they are counted but shown without a name.",
    ),
    "caveat.closed": (
        (
            "Yopilgani ma’lum bo‘lgan joylar olib tashlangan, lekin ba’zi yopilganlari xaritada "
            "qolgan bo‘lishi mumkin."
        ),
        (
            "Места, о закрытии которых известно, убраны, но часть закрывшихся может оставаться "
            "на карте."
        ),
        "Places known to have closed are removed, but some closed ones may still be on the map.",
    ),
    "caveat.residents": (
        (
            "Aholi soni — WorldPop 2026 bahosi (100 m katak), har bir tumanda statistika agentligi "
            "raqamiga ({date}) moslashtirilgan. Bu taxmin: faqat shu yerda yashovchilar, ishga yoki "
            "o‘qishga keladiganlar kirmaydi."
        ),
        (
            "Число жителей — оценка WorldPop 2026 (ячейки 100 м), подогнанная в каждом районе "
            "к данным Агентства статистики ({date}). Это оценка: только те, кто здесь живёт, без "
            "приезжающих на работу или учёбу."
        ),
        (
            "Residents are a WorldPop 2026 estimate (100 m cells), matched in each district to the "
            "statistics agency's figure ({date}). It is an estimate: only people who live here, "
            "not those who come to work or study."
        ),
    ),
    "caveat.dates": (
        "Xarita ma’lumotlari {date} holatiga.",
        "Данные карт по состоянию на {date}.",
        "Map data as of {date}.",
    ),
    "caveat.no_verdict": (
        (
            "Bu joy yaxshi yoki yomon ekanini aytmaymiz va savdoni bashorat qilmaymiz: faqat atrofda "
            "nima borligini ko‘rsatamiz."
        ),
        (
            "Мы не оцениваем, хорошее это место или плохое, и не прогнозируем продажи: только "
            "показываем, что есть вокруг."
        ),
        (
            "We do not say whether this spot is good or bad and we do not forecast sales: we only "
            "show what is around it."
        ),
    ),
}


def tr(lang: str, key: str, **params) -> str:
    text = pick(lang, *TEXT[key])
    return text.format(**params) if params else text


def number(value: float) -> str:
    """12300 -> '12 300' with a no-break space, as the rest of the product writes figures."""
    return f"{round(value):,}".replace(",", " ")


def category_name(key: str, lang: str) -> str:
    names = CATEGORY_NAMES.get(key)
    if names is None:
        return key.replace("_", " ")
    return pick(lang, *names)


def business_categories(business_type: str | BusinessType) -> tuple[list[str], list[str]]:
    """Competitor and complement categories; a category is never both.

    `business_type` is one of our type keys or a resolved profile (a custom kind's).
    """
    spec = resolve(business_type)
    if spec is None:
        return [], []
    competitors = list(spec.competitors)
    complements = [c for c in spec.complements if c not in competitors]
    return competitors, complements


def round_people(value: float) -> int:
    """People are an estimate: shown to the hundred (to the ten below a thousand)."""
    step = 100 if value >= 1000 else 10
    return int(round(value / step) * step)


def _iso_date(text: str | None) -> str | None:
    found = re.search(r"\d{4}-\d{2}-\d{2}", text or "")
    return found.group() if found else None


def sources(geo: GeoData) -> list[dict]:
    """The data behind the answer, each with its date and licence."""
    meta = geo.meta.get("sources", {})
    out = []
    for key, info in SOURCES.items():
        found = meta.get(key, {})
        if key == "stat_uz_district_population":
            date = geo.meta.get("population_reference_date") or _iso_date(found.get("release"))
        elif key == "worldpop_2026":
            date = found.get("retrieved")
        else:
            date = _iso_date(found.get("release")) or found.get("retrieved")
        out.append({"id": key, **info, "date": date, "release": found.get("release")})
    return out


def attribution() -> str:
    credits = [SOURCES[key]["credit"] for key in (*PLACE_SOURCES, "worldpop_2026")]
    return " · ".join([*credits, BASEMAP_CREDIT])


def data_date(geo: GeoData) -> str | None:
    """The newest of the place sources' dates: what 'as of' means for the counts."""
    dates = [s["date"] for s in sources(geo) if s["id"] in PLACE_SOURCES and s["date"]]
    return max(dates) if dates else None


def _item(found: Nearby, lang: str) -> dict:
    place = found.place
    return {
        "name": place.label(lang),
        "category": place.category,
        "category_name": category_name(place.category, lang),
        "chain": place.chain,
        "brand": place.brand,
        "distance_m": round(found.distance_m),
        "lat": place.lat,
        "lon": place.lon,
        "sources": list(place.sources),
    }


def _by_category(
    found: list[Nearby], order: list[str], lang: str, shapes: bool = False
) -> list[dict]:
    counts = {key: 0 for key in order}
    for item in found:
        counts[item.place.category] = counts.get(item.place.category, 0) + 1
    out = []
    for key, count in counts.items():
        row = {"key": key, "name": category_name(key, lang), "count": count}
        if shapes:
            row["shape"] = shape_of(key, order)
        out.append(row)
    return out


def shape_of(category: str, order: list[str]) -> str:
    """The competitor's shape on the map: by the category's place in the business's list."""
    index = order.index(category) if category in order else len(order)
    return SHAPES[index % len(SHAPES)]


def anchor_name(key: str, lang: str) -> str:
    return pick(lang, *ANCHOR_KINDS[key][1]) if key in ANCHOR_KINDS else key


def anchors_around(geo: GeoData, lat: float, lon: float, radius: int, lang: str) -> dict:
    """Schools, metro, bazaars... within the radius: counts per kind and the nearest ones."""
    found = [(a, d) for a, d in geo.anchors_near(lat, lon, radius) if a.kind in ANCHOR_KINDS]
    counts = {key: 0 for key in ANCHOR_KINDS}
    for anchor, _ in found:
        counts[anchor.kind] += 1
    return {
        "count": len(found),
        "kinds": [
            {
                "key": key,
                "letter": ANCHOR_KINDS[key][0],
                "name": anchor_name(key, lang),
                "count": count,
            }
            for key, count in counts.items()
            if count
        ],
        "items": [
            {
                "kind": anchor.kind,
                "letter": ANCHOR_KINDS[anchor.kind][0],
                "kind_name": anchor_name(anchor.kind, lang),
                "name": anchor.label(lang),
                "distance_m": round(d),
                "lat": anchor.lat,
                "lon": anchor.lon,
            }
            for anchor, d in found[:ANCHOR_LIMIT]
        ],
    }


def hex_field(geo: GeoData, lat: float, lon: float, radius: int) -> dict:
    """Residents per hexagon around the point, for the map's heat field (an estimate)."""
    reach = max(radius, HEX_MIN_RADIUS_M)
    cells = [
        [round(clat, 6), round(clon, 6), round(people)]
        for clat, clon, people in geo.population_hexes(lat, lon, reach, HEX_SIZE_M)
    ]
    return {
        "size_m": HEX_SIZE_M,
        "origin": list(HEX_ORIGIN),
        "radius_m": reach,
        "max": max((c[2] for c in cells), default=0),
        "cells": cells,
    }


def analyse(
    geo: GeoData, business_type: str | BusinessType, lat: float, lon: float, radius: int, lang: str
):
    """Competitors, complements and residents around a covered point."""
    competitor_cats, complement_cats = business_categories(business_type)
    rivals = geo.nearby(lat, lon, radius, competitor_cats)
    helpers = geo.nearby(lat, lon, radius, complement_cats)
    unnamed = sum(1 for n in rivals if not n.place.label(lang))
    people = geo.residents_within(lat, lon, radius)
    people_shown = round_people(people)
    count = len(rivals)
    return {
        "competitors": {
            "count": count,
            "minimum": True,
            "named": count - unnamed,
            "unnamed": unnamed,
            "chains": sum(1 for n in rivals if n.place.chain),
            "headline": tr(lang, "competitors_headline", radius=radius, n=count),
            "categories": _by_category(rivals, competitor_cats, lang, shapes=True),
            "items": [
                {**_item(n, lang), "shape": shape_of(n.place.category, competitor_cats)}
                for n in rivals[:NEAREST_LIMIT]
            ],
        },
        "complements": {
            "count": len(helpers),
            "minimum": True,
            "headline": tr(lang, "complements_headline", radius=radius, n=len(helpers)),
            "categories": _by_category(helpers, complement_cats, lang),
            "nearest": [_item(n, lang) for n in helpers[:5]],
        },
        "residents": {
            "count": people_shown,
            "approximate": True,
            "headline": tr(lang, "residents_headline", radius=radius, n=number(people_shown)),
            "reference_date": geo.meta.get("population_reference_date"),
        },
        "anchors": anchors_around(geo, lat, lon, radius, lang),
        "hexes": hex_field(geo, lat, lon, radius),
        "walk": {"metres_per_minute": WALK_M_PER_MIN, "minutes": list(WALK_MINUTES)},
        "unnamed": unnamed,
    }


def caveats(geo: GeoData, lang: str, unnamed: int = 0) -> list[dict]:
    out = [{"code": "minimum", "text": tr(lang, "caveat.minimum")}]
    if unnamed:
        out.append({"code": "unnamed", "text": tr(lang, "caveat.unnamed", n=unnamed)})
    out.append({"code": "closed", "text": tr(lang, "caveat.closed")})
    date = geo.meta.get("population_reference_date") or "2026-07-01"
    out.append({"code": "residents", "text": tr(lang, "caveat.residents", date=date)})
    if when := data_date(geo):
        out.append({"code": "dates", "text": tr(lang, "caveat.dates", date=when)})
    out.append({"code": "no_verdict", "text": tr(lang, "caveat.no_verdict")})
    return out


def plan_summary(geo: GeoData | None, business: dict, lang: str) -> dict | None:
    """The site facts the business plan quotes, at the plan's radius; None without a point."""
    lat, lon = business.get("lat"), business.get("lon")
    if geo is None or lat is None or lon is None or not geo.covered(lat, lon):
        return None
    profile = profile_of(business)
    result = analyse(geo, profile, lat, lon, DEFAULT_RADIUS, lang)
    competitor_cats, _ = business_categories(profile)
    return {
        "radius": DEFAULT_RADIUS,
        "competitors": result["competitors"]["count"],
        "competitor_kinds": [category_name(c, lang) for c in competitor_cats],
        "complements": result["complements"]["count"],
        "residents": result["residents"]["count"],
        "nearest": [
            {
                "name": item["name"],
                "category_name": item["category_name"],
                "distance_m": item["distance_m"],
            }
            for item in result["competitors"]["items"][:5]
        ],
        "date": data_date(geo),
        "population_date": geo.meta.get("population_reference_date"),
    }
