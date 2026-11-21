// The map on the location page, now the hexagon map of components/map (Centrix v2). Kept as an
// adapter with the earlier props so the page keeps working; pass `site` for the hexagons, the
// anchors and the walking rings. New code should use `HexMap` from '@/components/map' directly.

import HexMap from '@/components/map/hex-map'
import type { Lang, LatLon, Site, SitePlace } from '@/lib/api'

export interface SiteMapProps {
  lang: Lang
  start: LatLon
  point: LatLon | null
  radius: number
  rivals: SitePlace[]
  helpers: SitePlace[]
  bounds: [number, number, number, number] | null
  highlight: number | null
  /** The facts are being counted again for a new point. */
  busy: boolean
  onPick: (point: LatLon) => void
  onFail: () => void
  /** The whole answer of the site endpoint: adds hexagons, anchors and walking rings. */
  site?: Site | null
}

export default function SiteMap(props: SiteMapProps) {
  const { site } = props
  const rivals = site?.competitors ?? {
    count: props.rivals.length,
    minimum: true as const,
    named: 0,
    unnamed: 0,
    chains: 0,
    headline: '',
    categories: [],
    items: props.rivals,
  }
  return (
    <HexMap
      key={props.lang}
      lang={props.lang}
      point={props.point}
      start={props.start}
      radius={props.radius}
      site={{
        radius: props.radius,
        competitors: { ...rivals, items: props.rivals.length ? props.rivals : rivals.items },
        complements: site?.complements ?? {
          count: props.helpers.length,
          minimum: true,
          headline: '',
          categories: [],
          nearest: props.helpers,
        },
        anchors: site?.anchors,
        hexes: site?.hexes,
        walk: site?.walk,
      }}
      highlight={props.highlight === null ? null : { kind: 'competitor', index: props.highlight }}
      onMove={props.onPick}
      onFail={props.onFail}
      legend="compact"
      className="size-full"
    />
  )
}
