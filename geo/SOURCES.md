# Map data: sources and licences

Built 2026-11-17 by `backend/scripts/prepare_geo.py` from data collected from OpenStreetMap, Overture Maps, Foursquare OS Places and WorldPop (snapshot `20261011-2`, created 2026-10-10T21:59:17Z).

## Attribution to show with the map

> © OpenStreetMap contributors · Overture Maps Foundation · Foursquare OS Places · WorldPop · Protomaps

## Places (`places.json.gz`)

13966 open places in 39 categories (the competitor and complement categories of our business types). Places known to be closed (52 in the snapshot) are left out. The three sources were matched to each other in the snapshot so that one shop found in two sources is one place.

| Source | Release | Licence | Attribution |
|---|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/copyright) | geofabrik uzbekistan-261009.osm.pbf, replication timestamp 2026-10-09T20:21:04Z | Open Database License (ODbL) 1.0 | © OpenStreetMap contributors |
| [Overture Maps Foundation, Places theme](https://docs.overturemaps.org/attribution/) | 2026-09-23.1 | CDLA Permissive 2.0 (some records also under ODbL or Apache 2.0, per their sources) | © Overture Maps Foundation |
| [Foursquare Open Source Places](https://opensource.foursquare.com/os-places/) | dt=2026-09-15 | Apache License 2.0 | Foursquare OS Places |

Counts made from these places are a minimum: open maps miss places, especially small shops without a sign, and some places have no name.

## People living nearby (`population.json.gz`)

49256 H3 hexagons (resolution 10), each with its centre and an estimate of the people who live in it.

| Source | Release | Licence |
|---|---|---|
| [WorldPop, constrained population 100 m (R2025A), year 2026](https://www.worldpop.org/) | R2025A 2026 constrained 100 m | Creative Commons Attribution 4.0 (CC BY 4.0) |
| [Statistics Agency of Uzbekistan: permanent population by district](https://stat.uz) | permanent population by district, 2025-01-01 to 2026-07-01 | Official open data |

The WorldPop grid was scaled in each Tashkent district so that the district total matches the Statistics Agency's permanent population on 2026-07-01 (the raw grid was off by up to a factor of three in some districts). Hexagons in the 3 km band around the city keep the raw WorldPop figure. It counts residents only, not people who come to work or study.

## Basemap (`tashkent.pmtiles`, `fonts/`, `sprites/`)

- Tiles: Protomaps basemap 4.15.2, build 2026-10-10 ([https://build.protomaps.com/20261010.pmtiles](https://build.protomaps.com/20261010.pmtiles)), cut to [69.05, 41.1, 69.6, 41.48], max zoom 15. Data © OpenStreetMap contributors, ODbL 1.0.
- Fonts: Noto Sans glyph ranges from [protomaps/basemaps-assets](https://github.com/protomaps/basemaps-assets), SIL Open Font License 1.1 (`fonts/OFL.txt`).
- Sprites: Protomaps light sprite sheet, design CC0, icons MIT (`sprites/LICENSE.md`).
