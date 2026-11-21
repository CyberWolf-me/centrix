"""Make geo/anchors.json.gz: places that bring people past a shop (schools, metro, bazaars...).

Read once from our own basemap (geo/tashkent.pmtiles, built from OpenStreetMap by
Protomaps): the `pois` layer at zoom 15, kinds that draw foot traffic. Run with the two
readers it needs, which the app itself does not:

    uv run --with pmtiles --with mapbox-vector-tile python scripts/prepare_anchors.py

Rows: [lat, lon, anchor key, name, Uzbek name, Russian name].
"""

from __future__ import annotations

import gzip
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GEO = ROOT / "geo"
ZOOM = 15
DEDUPE_M = 300

# Protomaps `kind` -> our anchor key. Order of the keys is the legend's order.
KINDS = {
    "school": "school",
    "kindergarten": "kindergarten",
    "university": "university",
    "college": "university",
    "hospital": "clinic",
    "clinic": "clinic",
    "doctors": "clinic",
    "marketplace": "bazaar",
    "mall": "mall",
    "department_store": "mall",
    "place_of_worship": "mosque",
    "station": "metro",
    "bus_station": "bus",
    "office": "offices",
    "government": "offices",
    "townhall": "offices",
    "courthouse": "offices",
    "park": "park",
    "stadium": "park",
}


def _tiles(bbox: list[float]):
    west, south, east, north = bbox
    n = 2**ZOOM

    def tx(lon: float) -> int:
        return int((lon + 180) / 360 * n)

    def ty(lat: float) -> int:
        r = math.radians(lat)
        return int((1 - math.asinh(math.tan(r)) / math.pi) / 2 * n)

    for x in range(tx(west), tx(east) + 1):
        for y in range(ty(north), ty(south) + 1):
            yield x, y


def _lonlat(x: int, y: int, px: float, py: float, extent: int) -> tuple[float, float]:
    n = 2**ZOOM
    fx = (x + px / extent) / n
    fy = (y + (extent - py) / extent) / n  # mapbox-vector-tile flips y by default
    lon = fx * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * fy))))
    return lat, lon


def main() -> int:
    import mapbox_vector_tile
    from pmtiles.reader import MmapSource, Reader

    with gzip.open(GEO / "places.json.gz", "rt", encoding="utf-8") as fh:
        places = json.load(fh)
    bbox = places.get("bbox") or [69.05, 41.1, 69.6, 41.48]
    rows: dict[tuple, list] = {}
    with open(GEO / "tashkent.pmtiles", "rb") as fh:
        reader = Reader(MmapSource(fh))
        for x, y in _tiles(bbox):
            data = reader.get(ZOOM, x, y)
            if not data:
                continue
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            tile = mapbox_vector_tile.decode(data)
            layer = tile.get("pois")
            if not layer:
                continue
            extent = layer.get("extent", 4096)
            for feature in layer["features"]:
                props = feature.get("properties", {})
                key = KINDS.get(props.get("kind"))
                if key is None:
                    continue
                if key == "mosque" and props.get("religion") not in (None, "muslim"):
                    continue
                geom = feature.get("geometry", {})
                if geom.get("type") != "Point":
                    continue
                px, py = geom["coordinates"]
                lat, lon = _lonlat(x, y, px, py, extent)
                name = props.get("name") or None
                row = [
                    round(lat, 6),
                    round(lon, 6),
                    key,
                    name,
                    props.get("name:uz") or None,
                    props.get("name:ru") or None,
                ]
                rows[(round(lat, 5), round(lon, 5), key)] = row
    kept: list[list] = []
    for row in sorted(rows.values(), key=lambda r: (r[2], r[3] or "", r[0], r[1])):
        # One badge per named place: a station's platforms and a school's buildings are one.
        twin = any(
            k[2] == row[2]
            and k[3]
            and k[3] == row[3]
            and abs(k[0] - row[0]) * 111_195 < DEDUPE_M
            and abs(k[1] - row[1]) * 83_500 < DEDUPE_M
            for k in kept[-40:]
        )
        if not twin:
            kept.append(row)
    out = {
        "meta": {"source": "OpenStreetMap via Protomaps basemap (geo/tashkent.pmtiles)"},
        "rows": sorted(kept),
    }
    with gzip.open(GEO / "anchors.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    counts: dict[str, int] = {}
    for row in out["rows"]:
        counts[row[2]] = counts.get(row[2], 0) + 1
    print(len(out["rows"]), counts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
