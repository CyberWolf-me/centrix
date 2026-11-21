"""Build the small map data files in `geo/` from a merged snapshot of open map data.

The snapshot (October 2026) holds OpenStreetMap,
Overture Maps and Foursquare OS Places matched to each other, and the WorldPop grid;
`geo/SOURCES.md` lists each source, its release and its licence.

Run once, with an interpreter that has pandas, pyarrow, h3 and shapely (our backend has
none of them and does not need them: it reads the output with the standard library):

    <python with those packages> -I -X utf8 backend/scripts/prepare_geo.py \\
        --from <snapshot folder>

What it writes (the source folder is only read, never changed):

    geo/places.json.gz      open places of the categories our business types need
    geo/population.json.gz  people living in each H3 hexagon (centre lat/lon + people)
    geo/tashkent.pmtiles    the basemap tiles, copied unchanged
    geo/fonts/, geo/sprites/  the basemap's open label fonts and icons, copied unchanged
    geo/manifest.json       what was built, from which snapshot, with file checksums
    geo/SOURCES.md          sources, release dates, licences and the attribution to show

It also prints a short data quality report (thin categories, unnamed places, likely
duplicates), so the owner can judge how clean the data is.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import shutil
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import h3
import pandas as pd
import yaml
from shapely.geometry import shape

REPO = Path(__file__).resolve().parents[2]
BENCHMARKS = REPO / "backend" / "app" / "rules" / "benchmarks.yaml"

# The snapshot's district names (from OpenStreetMap) -> SOATO codes used by our statistics.
# Yangi Toshkent was formed in 2024 and has no code in our statistics list yet.
DISTRICT_SOATO = {
    "Uchtepa": "1726262",
    "Bektemir": "1726264",
    "Yunusobod": "1726266",
    "Mirzo Ulug‘bek": "1726269",
    "Mirobod": "1726273",
    "Shayhontohur": "1726277",
    "Olmazor": "1726280",
    "Sergeli": "1726283",
    "Yakkasaroy": "1726287",
    "Yashnobod": "1726290",
    "Yangi hayot": "1726292",
    "Chilonzor": "1726294",
    "Yangi Toshkent": None,
}
# Places that say where commercial life is, for a district's default map position.
COMMERCIAL_GROUPS = {"food_service", "food_retail", "retail", "services", "shopping_hub"}
SOURCE_BITS = {"osm": 1, "overture": 2, "fsq": 4}

LICENCES = {
    "osm": (
        "OpenStreetMap",
        "Open Database License (ODbL) 1.0",
        "https://www.openstreetmap.org/copyright",
        "© OpenStreetMap contributors",
    ),
    "overture_places": (
        "Overture Maps Foundation, Places theme",
        "CDLA Permissive 2.0 (some records also under ODbL or Apache 2.0, per their sources)",
        "https://docs.overturemaps.org/attribution/",
        "© Overture Maps Foundation",
    ),
    "fsq_os_places": (
        "Foursquare Open Source Places",
        "Apache License 2.0",
        "https://opensource.foursquare.com/os-places/",
        "Foursquare OS Places",
    ),
    "worldpop_2026": (
        "WorldPop, constrained population 100 m (R2025A), year 2026",
        "Creative Commons Attribution 4.0 (CC BY 4.0)",
        "https://www.worldpop.org/",
        "WorldPop (www.worldpop.org)",
    ),
    "stat_uz_district_population": (
        "Statistics Agency of Uzbekistan: permanent population by district",
        "Official open data",
        "https://stat.uz",
        "stat.uz",
    ),
}


def needed_categories() -> list[str]:
    """Every category any business type lists as a competitor or a complement."""
    types = yaml.safe_load(BENCHMARKS.read_text(encoding="utf-8"))["types"]
    cats: set[str] = set()
    for spec in types.values():
        cats.update(spec.get("competitors", []))
        cats.update(spec.get("complements", []))
    if not cats:
        raise SystemExit(f"no competitors/complements in {BENCHMARKS}")
    return sorted(cats)


def latest_snapshot(data: Path) -> Path:
    found = sorted(p for p in (data / "snapshots").iterdir() if (p / "manifest.json").exists())
    if not found:
        raise SystemExit(f"no snapshot with a manifest.json in {data / 'snapshots'}")
    return found[-1]


def text_or_none(value) -> str | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    value = " ".join(str(value).split())
    return value or None


def other_names(raw, name: str | None) -> tuple[str | None, str | None]:
    """The Uzbek and Russian names, kept only when they differ from the main one."""
    try:
        names = json.loads(raw) if isinstance(raw, str) and raw else {}
    except json.JSONDecodeError:
        names = {}
    uz = text_or_none(names.get("uz"))
    ru = text_or_none(names.get("ru"))
    return (uz if uz != name else None), (ru if ru != name else None)


def metres(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    k = math.pi / 180
    a = (
        math.sin((lat2 - lat1) * k / 2) ** 2
        + math.cos(lat1 * k) * math.cos(lat2 * k) * math.sin((lon2 - lon1) * k / 2) ** 2
    )
    return 2 * 6_371_008.8 * math.asin(math.sqrt(a))


def likely_duplicates(rows: list[list], categories: list[str]) -> Counter:
    """Same category and same name within 30 m: probably one place counted twice."""
    cells: dict[tuple[int, int, int], list[list]] = defaultdict(list)
    for row in rows:
        cells[(row[2], int(row[0] * 2000), int(row[1] * 2000))].append(row)
    found: Counter = Counter()
    for (cat, a, b), members in cells.items():
        for row in members:
            name = (row[3] or "").casefold()
            if not name:
                continue
            for da in (-1, 0, 1):
                for db in (-1, 0, 1):
                    for other in cells.get((cat, a + da, b + db), []):
                        if other is row or id(other) < id(row):
                            continue
                        if (other[3] or "").casefold() == name and metres(
                            row[0], row[1], other[0], other[1]
                        ) < 30:
                            found[categories[cat]] += 1
    return found


def build_places(snapshot: Path, categories: list[str], area) -> tuple[dict, dict]:
    df = pd.read_parquet(snapshot / "places.parquet")
    total = len(df)
    closed = int(df["closed_date"].notna().sum())
    open_places = df[df["closed_date"].isna()]

    # A district's default point: the median position of its commercial places.
    districts = []
    for district, soato in DISTRICT_SOATO.items():
        part = open_places[
            (open_places["district"] == district)
            & open_places["category_group"].isin(COMMERCIAL_GROUPS)
        ]
        if part.empty:
            continue
        districts.append(
            {
                "name": district,
                "soato": soato,
                "lat": round(float(part["lat"].median()), 5),
                "lon": round(float(part["lon"].median()), 5),
                "places": int((open_places["district"] == district).sum()),
            }
        )
    commercial = open_places[open_places["category_group"].isin(COMMERCIAL_GROUPS)]
    city = {
        "lat": round(float(commercial["lat"].median()), 5),
        "lon": round(float(commercial["lon"].median()), 5),
    }

    index = {cat: i for i, cat in enumerate(categories)}
    kept = open_places[open_places["category"].isin(index)]
    rows = []
    for rec in kept.itertuples(index=False):
        name = text_or_none(rec.name)
        uz, ru = other_names(rec.names, name)
        mask = sum(SOURCE_BITS.get(s, 0) for s in (rec.sources if rec.sources is not None else []))
        rows.append(
            [
                round(float(rec.lat), 6),
                round(float(rec.lon), 6),
                index[rec.category],
                name,
                uz,
                ru,
                1 if rec.is_chain else 0,
                text_or_none(rec.brand),
                mask,
            ]
        )
    rows.sort(key=lambda r: (r[0], r[1]))

    ring = [[round(x, 5), round(y, 5)] for x, y in area.exterior.coords]
    data = {
        "fields": ["lat", "lon", "category", "name", "name_uz", "name_ru", "chain", "brand", "src"],
        "source_bits": SOURCE_BITS,
        "categories": categories,
        "rows": rows,
        "districts": districts,
        "city": city,
        "area": ring,
        "bbox": [round(v, 5) for v in area.bounds],
    }

    # ------------------------------------------------------------ quality report
    by_cat = Counter(r[2] for r in rows)
    unnamed = Counter(r[2] for r in rows if not r[3])
    chains = Counter(r[2] for r in rows if r[6])
    single = Counter((r[2], r[8]) for r in rows)
    dups = likely_duplicates(rows, categories)
    outside_city = int(kept["district"].isna().sum())
    report = {
        "snapshot_places": total,
        "snapshot_closed": closed,
        "kept": len(rows),
        "kept_without_district": outside_city,
        "categories": {
            categories[i]: {
                "places": by_cat[i],
                "unnamed": unnamed[i],
                "chains": chains[i],
                "only_osm": single[(i, 1)],
                "only_overture": single[(i, 2)],
                "only_fsq": single[(i, 4)],
                "likely_duplicates": dups[categories[i]],
            }
            for i in range(len(categories))
        },
    }
    return data, report


def build_population(snapshot: Path) -> tuple[dict, dict]:
    df = pd.read_parquet(snapshot / "pop_hex.parquet")
    r10 = df[(df["res"] == 10) & (df["residents"] > 0)]
    rows = []
    for cell, people in zip(r10["h3"], r10["residents"], strict=True):
        lat, lon = h3.cell_to_latlng(h3.int_to_str(int(cell)))
        rows.append([round(lat, 5), round(lon, 5), round(float(people), 1)])
    rows.sort()
    city = r10[r10["district"].notna()]["residents"].sum()
    data = {
        "fields": ["lat", "lon", "people"],
        "cell": "H3 resolution 10 (about 0.015 km² each)",
        "rows": rows,
    }
    report = {
        "hexagons": len(rows),
        "people_total": round(float(r10["residents"].sum())),
        "people_in_city_districts": round(float(city)),
    }
    return data, report


def write_gz(path: Path, data: dict) -> None:
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    # mtime=0 keeps the file byte-identical between runs on the same input.
    with (
        path.open("wb") as fh,
        gzip.GzipFile(fileobj=fh, mode="wb", compresslevel=9, mtime=0) as gz,
    ):
        gz.write(raw)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def copy_tree(src: Path, dst: Path, patterns: tuple[str, ...]) -> int:
    if dst.exists():
        shutil.rmtree(dst)
    count = 0
    for pattern in patterns:
        for file in src.glob(pattern):
            if file.is_file():
                target = dst / file.relative_to(src)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, target)
                count += 1
    return count


def sources_md(manifest: dict, tiles: dict, report: dict, pop_report: dict, built: str) -> str:
    calib = manifest.get("checks", {})
    lines = [
        "# Map data: sources and licences",
        "",
        (
            f"Built {built} by `backend/scripts/prepare_geo.py` from data collected from OpenStreetMap, "
            f"Overture Maps, Foursquare OS Places and WorldPop (snapshot "
            f"`{manifest['snapshot_id']}`, created {manifest['created_at']})."
        ),
        "",
        "## Attribution to show with the map",
        "",
        (
            "> © OpenStreetMap contributors · Overture Maps Foundation · Foursquare OS Places · "
            "WorldPop · Protomaps"
        ),
        "",
        "## Places (`places.json.gz`)",
        "",
        (
            f"{report['kept']} open places in {len(report['categories'])} categories (the competitor "
            "and complement categories of our business types). Places known to be closed "
            f"({report['snapshot_closed']} in the snapshot) are left out. The three sources were "
            "matched to each other in the snapshot so that one shop found in two sources is one place."
        ),
        "",
        "| Source | Release | Licence | Attribution |",
        "|---|---|---|---|",
    ]
    for source in manifest["sources"]:
        if source["id"] not in ("osm", "overture_places", "fsq_os_places"):
            continue
        title, licence, url, credit = LICENCES[source["id"]]
        lines.append(f"| [{title}]({url}) | {source['release']} | {licence} | {credit} |")
    lines += [
        "",
        (
            "Counts made from these places are a minimum: open maps miss places, especially small "
            "shops without a sign, and some places have no name."
        ),
        "",
        "## People living nearby (`population.json.gz`)",
        "",
        (
            f"{pop_report['hexagons']} H3 hexagons (resolution 10), each with its centre and an "
            "estimate of the people who live in it."
        ),
        "",
        "| Source | Release | Licence |",
        "|---|---|---|",
    ]
    for source in manifest["sources"]:
        if source["id"] in ("worldpop_2026", "stat_uz_district_population"):
            title, licence, url, _ = LICENCES[source["id"]]
            lines.append(f"| [{title}]({url}) | {source['release']} | {licence} |")
    lines += [
        "",
        (
            "The WorldPop grid was scaled in each Tashkent district so that the district total "
            "matches the Statistics Agency's permanent population on "
            f"{calib.get('pop_reference_date', '2026-07-01')} (the raw grid was off by up to a "
            "factor of three in some districts). Hexagons in the 3 km band around the city keep "
            "the raw WorldPop figure. It counts residents only, not people who come to work or study."
        ),
        "",
        "## Basemap (`tashkent.pmtiles`, `fonts/`, `sprites/`)",
        "",
        (
            f"- Tiles: Protomaps basemap {tiles['basemap_version']}, build {tiles['build_date']} "
            f"([{tiles['source']}]({tiles['source']})), cut to {tiles['bbox']}, max zoom "
            f"{tiles['maxzoom']}. Data © OpenStreetMap contributors, ODbL 1.0."
        ),
        (
            "- Fonts: Noto Sans glyph ranges from "
            "[protomaps/basemaps-assets](https://github.com/protomaps/basemaps-assets), "
            "SIL Open Font License 1.1 (`fonts/OFL.txt`)."
        ),
        "- Sprites: Protomaps light sprite sheet, design CC0, icons MIT (`sprites/LICENSE.md`).",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--from", dest="data", required=True, type=Path, help="snapshot folder")
    parser.add_argument("--snapshot", help="snapshot id (default: the newest)")
    parser.add_argument("--assets", type=Path, help="map-assets folder (fonts, sprites)")
    parser.add_argument("--out", type=Path, default=REPO / "geo")
    args = parser.parse_args()

    data: Path = args.data.resolve()
    snapshot = data / "snapshots" / args.snapshot if args.snapshot else latest_snapshot(data)
    assets = (args.assets or data.parent / "web" / "public" / "map-assets").resolve()
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((snapshot / "manifest.json").read_text(encoding="utf-8"))
    tiles = json.loads((data / "tiles" / "manifest.json").read_text(encoding="utf-8"))
    study = json.loads((snapshot / "study_area.geojson").read_text(encoding="utf-8"))
    area_feature = next(f for f in study["features"] if f["properties"].get("role") == "study_area")
    # About 50 m of simplification: enough for "is this point in the covered area".
    area = shape(area_feature["geometry"]).simplify(0.0005, preserve_topology=True)

    categories = needed_categories()
    places, report = build_places(snapshot, categories, area)
    population, pop_report = build_population(snapshot)
    built = datetime.now(UTC).strftime("%Y-%m-%d")

    sources = {
        s["id"]: {"release": s["release"], "retrieved": s["retrieved"][:10], "url": s["url"]}
        for s in manifest["sources"]
    }
    meta = {
        "snapshot": manifest["snapshot_id"],
        "snapshot_created": manifest["created_at"],
        "built": built,
        "sources": sources,
        "population_reference_date": manifest.get("checks", {}).get("pop_reference_date"),
        "tiles": {k: tiles[k] for k in ("build_date", "basemap_version", "bbox", "maxzoom")},
    }
    places["meta"] = meta
    population["meta"] = meta

    write_gz(out / "places.json.gz", places)
    write_gz(out / "population.json.gz", population)
    shutil.copyfile(data / "tiles" / "tashkent.pmtiles", out / "tashkent.pmtiles")
    fonts = copy_tree(assets / "fonts", out / "fonts", ("*/*.pbf", "OFL.txt"))
    sprites = copy_tree(assets / "sprites", out / "sprites", ("v4/light*", "LICENSE.md"))
    (out / "SOURCES.md").write_text(
        sources_md(manifest, tiles, report, pop_report, built), encoding="utf-8", newline="\n"
    )

    files = sorted(p for p in out.rglob("*") if p.is_file() and p.name != "manifest.json")
    file_list = {
        p.relative_to(out).as_posix(): {"bytes": p.stat().st_size, "sha256": sha256(p)}
        for p in files
        if p.suffix in (".gz", ".pmtiles")
    }
    (out / "manifest.json").write_text(
        json.dumps({**meta, "files": file_list, "quality": report}, ensure_ascii=False, indent=1)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )

    total = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    print(f"snapshot {manifest['snapshot_id']} -> {out}")
    print(f"places kept {report['kept']} of {report['snapshot_places']}")
    print(f"population hexagons {pop_report['hexagons']}, people {pop_report['people_total']}")
    print(f"fonts {fonts} files, sprites {sprites} files, total {total / 1e6:.1f} MB")
    print()
    print(f"{'category':18} {'places':>6} {'unnamed':>7} {'chain':>5} {'osm':>5} {'ovt':>5} "
          f"{'fsq':>5} {'dup?':>4}")  # fmt: skip
    for cat, row in sorted(report["categories"].items(), key=lambda kv: kv[1]["places"]):
        print(
            f"{cat:18} {row['places']:6} {row['unnamed']:7} {row['chains']:5} "
            f"{row['only_osm']:5} {row['only_overture']:5} {row['only_fsq']:5} "
            f"{row['likely_duplicates']:4}"
        )


if __name__ == "__main__":
    main()
