"""Places and people around a point in Tashkent, from the files in `geo/`.

The files are made once by `scripts/prepare_geo.py` from open map data (OpenStreetMap,
Overture Maps, Foursquare OS Places) and a population grid (WorldPop, scaled to the
statistics agency's district totals). Here they are read with the standard library only.

- `places.json.gz`: open places of the categories our business types need, as rows of
  [lat, lon, category index, name, Uzbek name, Russian name, chain 0/1, brand, sources bits],
  plus each district's default point, the city's default point and the covered area.
- `population.json.gz`: rows of [lat, lon, people] for small hexagons (about 0.015 km² each).

Distances are great-circle (haversine) distances in metres. A point outside the covered
area gets no answer, because "nothing found" there would be a false zero.
"""

from __future__ import annotations

import gzip
import json
import math
import os
from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.config import REPO_ROOT

PLACES_FILE = "places.json.gz"
POPULATION_FILE = "population.json.gz"
ANCHORS_FILE = (
    "anchors.json.gz"  # optional: places that draw foot traffic (scripts/prepare_anchors.py)
)
TILES_FILE = "tashkent.pmtiles"

EARTH_RADIUS_M = 6_371_008.8
METRES_PER_DEGREE = math.pi * EARTH_RADIUS_M / 180
HEX_ORIGIN = (41.3, 69.25)  # where the hexagon grid of the map is anchored (central Tashkent)
GRID = 0.01  # degrees per index cell: about 1.1 km north-south, 0.8 km east-west here


def geo_dir() -> Path:
    """Where the map files live: `geo/` at the top of the repository, or APP_GEO_DIR."""
    return Path(os.environ.get("APP_GEO_DIR") or REPO_ROOT / "geo")


class GeoUnavailable(Exception):
    """The map data files are not on this server."""


@dataclass(frozen=True, slots=True)
class Place:
    lat: float
    lon: float
    category: str
    name: str | None
    name_uz: str | None
    name_ru: str | None
    chain: bool
    brand: str | None
    sources: tuple[str, ...]

    def label(self, lang: str) -> str | None:
        """The name in the page's language when the map has one, else the main name.

        The maps have no English names: English shows the Latin Uzbek one.
        """
        local = self.name_ru if lang == "ru" else self.name_uz
        return local or self.name


@dataclass(frozen=True, slots=True)
class Anchor:
    """A place that brings people past a shop: a school, a metro station, a bazaar..."""

    lat: float
    lon: float
    kind: str
    name: str | None
    name_uz: str | None
    name_ru: str | None

    def label(self, lang: str) -> str | None:
        local = self.name_ru if lang == "ru" else self.name_uz
        return local or self.name


@dataclass(frozen=True, slots=True)
class Nearby:
    place: Place
    distance_m: float


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def _cell(lat: float, lon: float) -> tuple[int, int]:
    return math.floor(lat / GRID), math.floor(lon / GRID)


def _cells_around(lat: float, lon: float, radius_m: float) -> Iterable[tuple[int, int]]:
    dlat = radius_m / METRES_PER_DEGREE
    dlon = radius_m / (METRES_PER_DEGREE * max(0.1, math.cos(math.radians(lat))))
    a0, b0 = _cell(lat - dlat, lon - dlon)
    a1, b1 = _cell(lat + dlat, lon + dlon)
    for a in range(a0, a1 + 1):
        for b in range(b0, b1 + 1):
            yield a, b


def _inside(lat: float, lon: float, ring: list[list[float]]) -> bool:
    """Ray casting; the ring is [[lon, lat], ...]."""
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


class GeoData:
    """Everything loaded from `geo/`, with a coarse grid index for radius searches."""

    def __init__(self, places: dict, population: dict, anchors: dict | None = None):
        self.meta: dict = places.get("meta", {})
        self.categories: list[str] = places["categories"]
        bits = places.get("source_bits", {"osm": 1, "overture": 2, "fsq": 4})
        self.places: list[Place] = []
        for lat, lon, cat, name, name_uz, name_ru, chain, brand, src in places["rows"]:
            self.places.append(
                Place(
                    lat=lat,
                    lon=lon,
                    category=self.categories[cat],
                    name=name,
                    name_uz=name_uz,
                    name_ru=name_ru,
                    chain=bool(chain),
                    brand=brand,
                    sources=tuple(s for s, bit in bits.items() if src & bit),
                )
            )
        self.districts: list[dict] = places.get("districts", [])
        self.city: dict = places["city"]
        self.area: list[list[float]] = places["area"]
        self.bbox: list[float] = places.get("bbox") or [
            min(p[0] for p in self.area),
            min(p[1] for p in self.area),
            max(p[0] for p in self.area),
            max(p[1] for p in self.area),
        ]
        self.population_meta: dict = population.get("meta", {})
        self.people: list[tuple[float, float, float]] = [tuple(r) for r in population["rows"]]

        self._place_grid: dict[tuple[int, int], list[int]] = {}
        for i, place in enumerate(self.places):
            self._place_grid.setdefault(_cell(place.lat, place.lon), []).append(i)
        self._people_grid: dict[tuple[int, int], list[int]] = {}
        for i, (lat, lon, _) in enumerate(self.people):
            self._people_grid.setdefault(_cell(lat, lon), []).append(i)
        self.anchors: list[Anchor] = [
            Anchor(lat, lon, kind, name, name_uz, name_ru)
            for lat, lon, kind, name, name_uz, name_ru in (anchors or {}).get("rows", [])
        ]
        self._anchor_grid: dict[tuple[int, int], list[int]] = {}
        for i, anchor in enumerate(self.anchors):
            self._anchor_grid.setdefault(_cell(anchor.lat, anchor.lon), []).append(i)

    # ------------------------------------------------------------ questions

    def covered(self, lat: float, lon: float) -> bool:
        """Whether the point lies in the area the data covers (Tashkent and a 3 km band)."""
        w, s, e, n = self.bbox
        return w <= lon <= e and s <= lat <= n and _inside(lat, lon, self.area)

    def nearby(
        self, lat: float, lon: float, radius_m: float, categories: Iterable[str]
    ) -> list[Nearby]:
        """Places of the given categories within the radius, nearest first."""
        wanted = set(categories)
        found = []
        for cell in _cells_around(lat, lon, radius_m):
            for i in self._place_grid.get(cell, ()):
                place = self.places[i]
                if place.category not in wanted:
                    continue
                d = distance_m(lat, lon, place.lat, place.lon)
                if d <= radius_m:
                    found.append(Nearby(place, d))
        found.sort(key=lambda n: (n.distance_m, n.place.name or ""))
        return found

    def residents_within(self, lat: float, lon: float, radius_m: float) -> float:
        """People living in the hexagons whose centre is within the radius."""
        total = 0.0
        for cell in _cells_around(lat, lon, radius_m):
            for i in self._people_grid.get(cell, ()):
                plat, plon, people = self.people[i]
                if distance_m(lat, lon, plat, plon) <= radius_m:
                    total += people
        return total

    def anchors_near(self, lat: float, lon: float, radius_m: float) -> list[tuple[Anchor, float]]:
        """Anchors within the radius, nearest first, with their distance in metres."""
        found = []
        for cell in _cells_around(lat, lon, radius_m):
            for i in self._anchor_grid.get(cell, ()):
                anchor = self.anchors[i]
                d = distance_m(lat, lon, anchor.lat, anchor.lon)
                if d <= radius_m:
                    found.append((anchor, d))
        found.sort(key=lambda pair: pair[1])
        return found

    def population_hexes(
        self, lat: float, lon: float, radius_m: float, size_m: float
    ) -> list[tuple[float, float, float]]:
        """People per hexagon on a fixed flat-top grid, for every hexagon centred in the radius.

        The grid is laid on a local plane anchored at HEX_ORIGIN, so the same hexagons come
        back wherever the point moves. Each small population hexagon of the data counts in
        the grid hexagon that holds its centre. Returns (lat, lon, people) per hexagon.
        """
        cos0 = math.cos(math.radians(HEX_ORIGIN[0]))

        def to_xy(a: float, b: float) -> tuple[float, float]:
            return (b - HEX_ORIGIN[1]) * METRES_PER_DEGREE * cos0, (a - HEX_ORIGIN[0]) * (
                METRES_PER_DEGREE
            )

        def to_axial(x: float, y: float) -> tuple[int, int]:
            q = (2 / 3 * x) / size_m
            r = (-1 / 3 * x + math.sqrt(3) / 3 * y) / size_m
            cx, cz = q, r
            cy = -cx - cz
            rx, ry, rz = round(cx), round(cy), round(cz)
            dx, dy, dz = abs(rx - cx), abs(ry - cy), abs(rz - cz)
            if dx > dy and dx > dz:
                rx = -ry - rz
            elif dy <= dz:
                rz = -rx - ry
            return rx, rz

        def centre(q: int, r: int) -> tuple[float, float]:
            x = size_m * 1.5 * q
            y = size_m * math.sqrt(3) * (r + q / 2)
            return HEX_ORIGIN[0] + y / METRES_PER_DEGREE, HEX_ORIGIN[1] + x / (
                METRES_PER_DEGREE * cos0
            )

        people: dict[tuple[int, int], float] = {}
        for cell in _cells_around(lat, lon, radius_m + size_m):
            for i in self._people_grid.get(cell, ()):
                plat, plon, count = self.people[i]
                key = to_axial(*to_xy(plat, plon))
                people[key] = people.get(key, 0.0) + count
        q0, r0 = to_axial(*to_xy(lat, lon))
        reach = int(radius_m / (size_m * 1.5)) + 2
        out = []
        for q in range(q0 - reach, q0 + reach + 1):
            for r in range(r0 - reach - abs(q - q0), r0 + reach + abs(q - q0) + 1):
                clat, clon = centre(q, r)
                if distance_m(lat, lon, clat, clon) <= radius_m:
                    out.append((clat, clon, people.get((q, r), 0.0)))
        return out

    def district_point(self, soato: str | None) -> tuple[float, float] | None:
        """Where a district's map opens: the middle of its shops and services."""
        if soato:
            for district in self.districts:
                if district.get("soato") == soato:
                    return district["lat"], district["lon"]
        return None

    def city_point(self) -> tuple[float, float]:
        return self.city["lat"], self.city["lon"]


@lru_cache(maxsize=4)
def _load(directory: str) -> GeoData:
    folder = Path(directory)
    try:
        with gzip.open(folder / PLACES_FILE, "rt", encoding="utf-8") as fh:
            places = json.load(fh)
        with gzip.open(folder / POPULATION_FILE, "rt", encoding="utf-8") as fh:
            population = json.load(fh)
    except (OSError, ValueError, KeyError) as error:
        raise GeoUnavailable(f"map data not readable in {folder}: {error}") from error
    anchors = None
    if (folder / ANCHORS_FILE).is_file():
        try:
            with gzip.open(folder / ANCHORS_FILE, "rt", encoding="utf-8") as fh:
                anchors = json.load(fh)
        except (OSError, ValueError):
            anchors = None  # the anchors are a nice extra, never a reason to lose the map
    return GeoData(places, population, anchors)


def load(directory: Path | None = None) -> GeoData:
    """The map data, read once per folder. Raises GeoUnavailable when the files are missing."""
    folder = (directory or geo_dir()).resolve()
    if not (folder / PLACES_FILE).is_file() or not (folder / POPULATION_FILE).is_file():
        raise GeoUnavailable(f"no map data in {folder}")
    return _load(str(folder))


def try_load() -> GeoData | None:
    try:
        return load()
    except GeoUnavailable:
        return None
