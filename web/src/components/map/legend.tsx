// The map's legend: only what is on the map now. Light enough to sit on the map or beside it.

import { useTranslation } from 'react-i18next'
import { number } from '@/lib/format'
import { cn } from '@/lib/utils'
import { AnchorBadge, BRAND_INK, HEX_RAMP, ShapeIcon, TEAL, VIOLET } from './shapes'
import { ALL_LAYERS, type MapLayer, type MapSite } from './types'

export function HexMapLegend({
  site,
  layers = ALL_LAYERS,
  radius,
  compact = false,
  suggested = false,
  className,
}: {
  site: MapSite
  layers?: MapLayer[]
  radius?: number
  compact?: boolean
  /** Centrix's numbered suggestions are on the map. */
  suggested?: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const on = (layer: MapLayer) => layers.includes(layer)
  const rivals = site.competitors?.categories.filter((c) => c.count > 0) ?? []
  const kinds = site.anchors?.kinds ?? []
  const ramp = `linear-gradient(90deg, ${HEX_RAMP.slice(1)
    .map(([stop, colour]) => `${colour} ${Math.round(stop * 100)}%`)
    .join(', ')})`
  const minutes = site.walk?.minutes ?? [5, 10]

  return (
    <div
      className={cn(
        'rounded-xl border border-line bg-white/92 px-3 py-2.5 text-[0.72rem] leading-tight text-ink shadow-card backdrop-blur-sm',
        className,
      )}
    >
      <div className={cn('flex flex-wrap items-center gap-x-3.5 gap-y-1.5', !compact && 'max-w-[34rem]')}>
        {on('pin') && (
          <span className="inline-flex items-center gap-1.5">
            <span className="relative inline-grid size-3 place-items-center">
              <span className="absolute inset-0 rounded-full bg-brand/30" />
              <span className="size-2 rounded-full border border-white bg-ink" />
            </span>
            {t('map.legend.spot')}
          </span>
        )}
        {suggested && (
          <span className="inline-flex items-center gap-1.5">
            <span className="grid size-3.5 place-items-center rounded-full border border-white text-[0.5rem] font-bold text-white" style={{ background: VIOLET }}>
              1
            </span>
            {t('map.legend.suggested')}
          </span>
        )}
        {on('competitors') &&
          rivals.map((c) => (
            <span key={c.key} className="inline-flex items-center gap-1">
              <ShapeIcon shape={c.shape} size={13} />
              <span>
                {c.name} <span className="num text-quiet">{number(c.count)}</span>
              </span>
            </span>
          ))}
        {on('complements') && (site.complements?.nearest.length ?? 0) > 0 && (
          <span className="inline-flex items-center gap-1.5">
            <span className="size-2 rounded-full border border-white" style={{ background: TEAL }} />
            {t('map.legend.complements')}
          </span>
        )}
        {on('radius') && radius && (
          <span className="inline-flex items-center gap-1.5">
            <span className="h-0.5 w-3.5 rounded-full" style={{ background: BRAND_INK }} />
            {t('map.legend.radius', { n: number(radius) })}
          </span>
        )}
        {on('walk') && (
          <span className="inline-flex items-center gap-1.5">
            <span className="w-3.5 border-t border-dashed border-ink/50" />
            {t('map.legend.walk', { list: minutes.join(' · ') })}
          </span>
        )}
      </div>
      {on('anchors') && kinds.length > 0 && (
        <div className="mt-1.5 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-quiet">
          {kinds.map((kind) => (
            <span key={kind.key} className="inline-flex items-center gap-1">
              <AnchorBadge letter={kind.letter} size={13} />
              {kind.name}
            </span>
          ))}
        </div>
      )}
      {on('hexes') && site.hexes && site.hexes.cells.length > 0 && (
        <div className="mt-1.5 flex items-center gap-2 text-quiet">
          <span>{t('map.legend.people')}</span>
          <span className="text-[0.65rem]">{t('map.legend.fewer')}</span>
          <span className="h-2 w-16 rounded-full" style={{ background: ramp }} />
          <span className="text-[0.65rem]">{t('map.legend.more')}</span>
        </div>
      )}
    </div>
  )
}
