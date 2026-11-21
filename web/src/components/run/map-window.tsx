// The map window: the hexagon map around the owner's spot. While Centrix counts the competitors
// they appear one by one, nearest first, and the spotlight sits on the one being counted.

import { useTranslation } from 'react-i18next'
import { Map as MapIcon } from 'lucide-react'
import { HexMap, HexMapLegend } from '@/components/map'
import type { Lang, LatLon, Site } from '@/lib/api'
import { number } from '@/lib/format'
import { Window } from './windows'

export function MapWindow({
  lang,
  site,
  counting,
  reveal,
  active,
  compact = false,
  onProject,
  className,
}: {
  lang: Lang
  site: Site | undefined
  /** Centrix is counting the competitors now. */
  counting: boolean
  /** Competitors shown so far (all when not counting). */
  reveal: number
  active: boolean
  compact?: boolean
  onProject?: (project: (p: LatLon) => { x: number; y: number }) => void
  className?: string
}) {
  const { t } = useTranslation()
  const point = site?.point ?? null
  const total = site?.competitors?.count ?? 0
  const items = site?.competitors?.items.length ?? 0
  const shown = Math.min(reveal, items)
  const status = !point
    ? t('run.map.none')
    : counting
      ? t('run.map.counting', { n: number(shown), total: number(total) })
      : site?.competitors
        ? t('run.map.done', { n: number(total), r: number(site.radius) })
        : t('run.map.idle')
  return (
    <Window
      id="map"
      title={t('run.win.map')}
      icon={<MapIcon className="size-4" aria-hidden="true" />}
      status={<span className="num">{status}</span>}
      active={active}
      className={className}
    >
      {site && (point || site.start) ? (
        <HexMap
          key={lang}
          lang={lang}
          point={point}
          start={site.start}
          radius={site.radius}
          site={site}
          interactive={false}
          intro
          reveal={counting ? shown : undefined}
          highlight={counting && shown > 0 ? { kind: 'competitor', index: shown - 1 } : null}
          fit={site.radius * (compact ? 1.05 : 1.2)}
          padding={compact ? { top: 20, bottom: 20, left: 20, right: 20 } : { top: 30, bottom: 70, left: 30, right: 30 }}
          onProject={onProject}
          className="absolute inset-0"
        />
      ) : (
        <div className="dotgrid absolute inset-0 bg-frost" />
      )}
      {site?.competitors && !compact && (
        <HexMapLegend
          site={site}
          radius={site.radius}
          layers={['pin', 'competitors', 'hexes']}
          compact
          className="absolute bottom-2.5 left-2.5 z-10 max-w-[calc(100%-1.25rem)] px-2.5 py-1.5 text-[0.66rem]"
        />
      )}
    </Window>
  )
}
