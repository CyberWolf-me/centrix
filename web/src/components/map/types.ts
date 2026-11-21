import type { Lang, LatLon, Site } from '@/lib/api'

/** What the map draws: a `Site` (GET /businesses/:id/site) or `startApi.aroundDetail(...)` fits. */
export interface MapSite {
  radius?: number
  competitors?: Site['competitors']
  complements?: Site['complements']
  anchors?: Site['anchors']
  hexes?: Site['hexes']
  walk?: Site['walk']
}

export type MapLayer = 'hexes' | 'walk' | 'radius' | 'competitors' | 'complements' | 'anchors' | 'pin'
export const ALL_LAYERS: MapLayer[] = ['hexes', 'walk', 'radius', 'competitors', 'complements', 'anchors', 'pin']

/** What the map spotlights (a pulsing violet ring): an item of `site` by its index, or a point. */
export type MapHighlight =
  | { kind: 'competitor' | 'anchor' | 'complement'; index: number }
  | ({ kind: 'point' } & LatLon)
  | null

export interface HexMapProps {
  /** Labels on the basemap follow it; remount the map (key={lang}) to change it. */
  lang: Lang
  /** The owner's spot. Null: no pin and no layers around it; the camera looks at `start`. */
  point: LatLon | null
  /** Where the camera looks when there is no point (a district's or the city's middle). */
  start?: LatLon | null
  /** The analysis circle in metres (competitors counted inside). Default: site.radius or 500. */
  radius?: number
  /** The facts to draw. Without it only the basemap and the pin are shown. */
  site?: MapSite | null
  /** Layers to show. Default: all. */
  layers?: MapLayer[]
  /** Pan, zoom and popups. Default true. False: a still picture (run screen, thumbnails). */
  interactive?: boolean
  /** With `interactive`: Ctrl+scroll to zoom, two fingers to pan. Default true. */
  cooperative?: boolean
  /** Zoom buttons when interactive. Default true. */
  controls?: boolean
  /** Picking: a click on the map or dragging the pin calls it. The parent saves and passes the new point back. */
  onMove?: (point: LatLon) => void
  /**
   * Spots Centrix suggests, drawn as numbered violet pins (1, 2, 3...) with a white ring, apart
   * from the owner's ink pin. Without a `point` the camera fits them all (across the whole city
   * if need be). A spot's district, when given, is read out with its pin.
   */
  suggestions?: (LatLon & { district?: { name: string | null } })[] | null
  /** A suggested pin was clicked or tapped: its index in `suggestions`. */
  onSuggestion?: (index: number) => void
  /** The suggestion to lift (a card under the mouse, say). */
  activeSuggestion?: number | null
  /** Spotlight a competitor, an anchor, a shop or a point (run screen). */
  highlight?: MapHighlight
  /** Show only the first N competitors (nearest first): the run screen counts them one by one. */
  reveal?: number
  /** Fly in from the city the first time the camera goes to the spot. */
  intro?: boolean
  /** Metres around the spot to keep in view. Default: radius × 1.12 (1400 without a point). */
  fit?: number
  /** Room kept free around the circle, in pixels (for windows drawn over the map). */
  padding?: { top: number; right: number; bottom: number; left: number }
  /** A legend in the bottom-left corner. 'compact': one line per group. */
  legend?: boolean | 'compact'
  className?: string
  onReady?: () => void
  /** The map could not start (no WebGL); the component shows a short note itself. */
  onFail?: () => void
  /** Called on every camera change with a function from a place to pixels in the map box. */
  onProject?: (project: (point: LatLon) => { x: number; y: number }) => void
}
