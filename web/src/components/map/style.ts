// The one basemap every map uses (Centrix v2): frost land, white roads, soft sky water and quiet
// labels in the page's language (Latin where the map has no name in it). No shop icons (the only
// dots are the owner's competitors and the anchors we draw ourselves) and no green parks (green
// means money in this product). Everything is served by our own server from geo/: tiles, label
// fonts and icons. No request leaves the site.

import { layers, namedFlavor, type Flavor } from '@protomaps/basemaps'
import type { StyleSpecification } from 'maplibre-gl'
import type { Lang } from '@/lib/api'

const PORCELAIN = '#eef1f5' // frost
const LAND = '#e9edf2' // land use areas: a shade under the page
const PARK = '#e5eaef'
const WATER = '#d9e2ec' // quiet grey-blue, so the residents' blue never reads as water
const WATER_LABEL = '#4a77a8'
const BUILDING = '#e2e7ed'
const ROAD = '#ffffff'
const ROAD_SMALL = '#fafbfc'
const CASING = '#dde3ea' // the product's line colour
const TUNNEL = '#e8ecf1'
const INK = '#0d1b2a'
const QUIET = '#5a6878'
const FAINT = '#8a96a3'
const HALO = '#f4f6f9'

function flavor(): Flavor {
  const light = namedFlavor('light')
  return {
    ...light,
    background: PORCELAIN,
    earth: PORCELAIN,
    park_a: PARK,
    park_b: PARK,
    wood_a: PARK,
    wood_b: PARK,
    scrub_a: PARK,
    scrub_b: PARK,
    hospital: LAND,
    industrial: LAND,
    school: LAND,
    zoo: LAND,
    military: LAND,
    aerodrome: LAND,
    pedestrian: '#f5f7f9',
    beach: LAND,
    sand: LAND,
    glacier: LAND,
    runway: BUILDING,
    water: WATER,
    pier: LAND,
    buildings: BUILDING,
    tunnel_other_casing: CASING,
    tunnel_minor_casing: CASING,
    tunnel_link_casing: CASING,
    tunnel_major_casing: CASING,
    tunnel_highway_casing: CASING,
    tunnel_other: TUNNEL,
    tunnel_minor: TUNNEL,
    tunnel_link: TUNNEL,
    tunnel_major: TUNNEL,
    tunnel_highway: TUNNEL,
    minor_service_casing: CASING,
    minor_casing: CASING,
    link_casing: CASING,
    major_casing_late: CASING,
    highway_casing_late: CASING,
    major_casing_early: CASING,
    highway_casing_early: CASING,
    other: ROAD_SMALL,
    minor_service: ROAD_SMALL,
    minor_a: ROAD_SMALL,
    minor_b: ROAD,
    link: ROAD,
    major: ROAD,
    highway: ROAD,
    railway: '#cbd3dc',
    boundaries: '#c2cbd5',
    bridges_other_casing: CASING,
    bridges_minor_casing: CASING,
    bridges_link_casing: CASING,
    bridges_major_casing: CASING,
    bridges_highway_casing: CASING,
    bridges_other: ROAD_SMALL,
    bridges_minor: ROAD,
    bridges_link: ROAD,
    bridges_major: ROAD,
    bridges_highway: ROAD,
    roads_label_minor: FAINT,
    roads_label_minor_halo: ROAD,
    roads_label_major: QUIET,
    roads_label_major_halo: ROAD,
    ocean_label: WATER_LABEL,
    subplace_label: QUIET,
    subplace_label_halo: HALO,
    city_label: INK,
    city_label_halo: HALO,
    state_label: FAINT,
    state_label_halo: HALO,
    country_label: FAINT,
    address_label: FAINT,
    address_label_halo: ROAD,
    landcover: {
      grassland: PARK,
      barren: PORCELAIN,
      urban_area: PORCELAIN,
      farmland: PARK,
      glacier: PORCELAIN,
      scrub: PARK,
      forest: PARK,
    },
  }
}

// Shop and service icons would read as more competitors; house numbers are noise here.
const LEFT_OUT = new Set(['pois', 'address_label'])

export function mapStyle(lang: Lang): StyleSpecification {
  const origin = window.location.origin
  return {
    version: 8,
    glyphs: `${origin}/geo/fonts/{fontstack}/{range}.pbf`,
    sprite: `${origin}/geo/sprites/v4/light`,
    sources: {
      protomaps: {
        type: 'vector',
        url: `pmtiles://${origin}/geo/tashkent.pmtiles`,
        attribution: '© OpenStreetMap contributors · Protomaps',
      },
    },
    layers: layers('protomaps', flavor(), { lang }).filter((layer) => !LEFT_OUT.has(layer.id)),
  }
}
