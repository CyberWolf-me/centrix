// The map of Centrix v2 (hexagon style): hexagons of residents, walking rings, competitors as red
// shapes per category, anchors as ink letter badges, the owner's spot as an ink pin with a
// pulsing brand ring. MapLibre loads lazily: importing this file costs nothing until a map shows.
//
//   import { HexMap, HexMapLegend } from '@/components/map'
//
//   <HexMap
//     lang={lang}                      // basemap labels; remount with key={lang} to change
//     point={site.point}               // the owner's spot (LatLon | null)
//     start={site.start}               // where to look when there is no point (optional)
//     radius={500}                     // analysis circle, metres (default site.radius ?? 500)
//     site={site}                      // Site from useSite(), or startApi.aroundDetail(...)
//     layers={['hexes','walk','radius','competitors','complements','anchors','pin']}  // default all
//     interactive                      // pan/zoom/popups (default true); false = still picture
//     cooperative                      // Ctrl+scroll / two fingers (default true)
//     controls                         // zoom buttons (default true)
//     onMove={(p) => save(p)}          // picking: click or drag the pin; parent passes the new point back
//     suggestions={spots}              // Centrix's suggested spots: numbered violet pins (LatLon[])
//     onSuggestion={(i) => pick(i)}    // a suggested pin was tapped
//     activeSuggestion={0}             // lift one (a card under the mouse)
//     highlight={{ kind: 'competitor', index: 0 }}  // pulsing violet spotlight (or 'anchor' | 'complement' | {kind:'point',lat,lon})
//     reveal={12}                      // only the first N competitors (nearest first)
//     intro                            // fly in from the city the first time
//     fit={800}                        // metres around the spot kept in view (default radius × 1.12)
//     padding={{ top, right, bottom, left }}  // pixels kept free (windows over the map)
//     legend                           // legend in the bottom-left corner ('compact' for one block)
//     className="h-96 rounded-2xl"     // the box; the map fills it (give it a height)
//     onReady={() => {}} onFail={() => {}}
//     onProject={(project) => ...}     // place -> pixels in the box, on every camera change
//   />
//
// Data: the site endpoint now also returns `anchors`, `hexes` and `walk`, and a `shape` on each
// competitor category and item. `HexMapLegend({ site, layers?, radius?, compact? })` is the same
// legend as an HTML block for use beside the map. `ShapeIcon` and `AnchorBadge` draw the marks in lists.

import { createElement, lazy, Suspense } from 'react'
import type { HexMapProps } from './types'

export type { HexMapProps, MapHighlight, MapLayer, MapSite } from './types'
export { ALL_LAYERS } from './types'
export { HexMapLegend } from './legend'
export { AnchorBadge, ShapeIcon } from './shapes'

const Lazy = lazy(() => import('./hex-map'))

export function HexMap(props: HexMapProps) {
  return createElement(
    Suspense,
    { fallback: createElement('div', { className: `dotgrid bg-frost ${props.className ?? ''}` }) },
    createElement(Lazy, props),
  )
}
