// Official statistics for the owner's place: one lead figure, the others in a ruled list.

import type { TFunction } from 'i18next'
import { ExternalLink, MapPin, Minus, TrendingDown, TrendingUp } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { SourceLink, Why } from '@/components/app/parts'
import { useLongDate } from './date'
import type { Indicator } from '@/lib/api'
import { number, percent } from '@/lib/format'
import { cn } from '@/lib/utils'

type Fix = (text: string) => string

/** The figure as the statistics agency gives it: 263,7 (thousand people), 7 282 876 (so'm). */
function indicatorNumber(indicator: Indicator): string {
  const value = indicator.value
  const decimals = Number.isInteger(value) || Math.abs(value) >= 1000 ? 0 : 1
  return number(value, decimals)
}

function hostOf(url: string): string {
  try {
    return new URL(url).hostname
  } catch {
    return url
  }
}

/** Change against the previous period, in words, with an icon. Never coloured: it is information. */
export function Change({ indicator, tone = 'light' }: { indicator: Indicator; tone?: 'light' | 'dark' }) {
  const { t } = useTranslation()
  const previous = indicator.previous
  if (!previous || !previous.value) return null
  const share = (indicator.value - previous.value) / previous.value
  const size = Math.abs(share)
  const pct = percent(size, size < 0.1 ? 1 : 0)
  const flat = pct === '0%'
  const direction = flat ? 'flat' : share > 0 ? 'up' : 'down'
  const Icon = { up: TrendingUp, down: TrendingDown, flat: Minus }[direction]
  return (
    <p
      className={cn(
        'flex items-center gap-1.5 text-[0.82rem] leading-snug',
        tone === 'dark' ? 'text-white/75' : 'text-quiet',
      )}
    >
      <Icon className={cn('size-4 shrink-0', tone === 'dark' ? 'text-white/60' : 'text-ink/50')} aria-hidden="true" />
      <span>{t(`market.${direction}`, { year: previous.period, pct })}</span>
    </p>
  )
}

function metaLine(indicator: Indicator, fix: Fix, t: TFunction) {
  return [
    t('market.year', { year: indicator.period }),
    indicator.period_note ? fix(indicator.period_note) : null,
    t(`market.level.${indicator.level}`),
  ]
    .filter(Boolean)
    .join(' · ')
}

/** The lead figure, on the dark surface: usually how many people live here. */
export function LeadIndicator({
  indicator,
  businesses,
  place,
  fix,
}: {
  indicator: Indicator
  businesses: Indicator | null
  place: string
  fix: Fix
}) {
  const { t } = useTranslation()
  const day = useLongDate()
  // How crowded the place is with businesses: a simple ratio of two official figures.
  const perThousand =
    indicator.key === 'population' && businesses && indicator.value_full > 0
      ? (businesses.value_full / indicator.value_full) * 1000
      : null
  return (
    <div className="flex h-full flex-col">
      <p className="flex items-center gap-1.5 text-[0.88rem] text-white/60">
        <MapPin className="size-4" aria-hidden="true" />
        {place}
      </p>
      <h2 className="mt-8 max-w-[22ch] text-[1.05rem] font-medium leading-snug text-white/80">
        {fix(indicator.label)}
      </h2>
      <p className="mt-3 flex flex-wrap items-baseline gap-x-3 leading-none">
        <span className="num text-[clamp(3.6rem,7vw,5.2rem)] font-semibold tracking-tight text-white">
          {indicatorNumber(indicator)}
        </span>
        <span className="text-[1.15rem] font-medium text-white/70">{fix(indicator.unit)}</span>
      </p>
      <p className="mt-4 text-[0.85rem] text-white/60">{metaLine(indicator, fix, t)}</p>
      <div className="mt-2">
        <Change indicator={indicator} tone="dark" />
      </div>
      {perThousand !== null && businesses && (
        <div className="mt-8 border-t border-white/15 pt-6">
          <div className="flex items-start justify-between gap-4">
            <p className="text-[0.9rem] leading-snug text-white/70">{t('market.density.label')}</p>
            <Why tone="dark">
              {t('market.density.why', {
                businesses: number(businesses.value_full),
                year1: businesses.period,
                people: number(indicator.value_full),
                year2: indicator.period,
                result: number(perThousand, 1),
              })}
            </Why>
          </div>
          <p className="mt-2 leading-none">
            <span className="num text-[2.2rem] font-semibold text-white">{number(perThousand, 1)}</span>
            <span className="ml-2 text-[0.95rem] text-white/65">{t('market.density.unit')}</span>
          </p>
        </div>
      )}
      <div className="mt-auto flex flex-wrap items-center gap-x-4 gap-y-1 pt-10 text-[0.82rem] text-white/55">
        <a
          href={indicator.source_url}
          target="_blank"
          rel="noreferrer"
          title={fix(indicator.source_title)}
          className="inline-flex items-center gap-1 rounded text-white/85 underline decoration-white/30 underline-offset-4 transition-colors hover:decoration-white"
        >
          {hostOf(indicator.source_url)}
          <ExternalLink className="size-3.5" aria-hidden="true" />
        </a>
        {indicator.source_updated && <span>{t('market.updated', { date: day(indicator.source_updated) })}</span>}
      </div>
      {indicator.stale && <p className="mt-2 text-[0.82rem] text-gold">{t('market.stale')}</p>}
    </div>
  )
}

/** One official figure on a ruled line, with its year, coverage, change and source. */
export function IndicatorRow({ indicator, fix }: { indicator: Indicator; fix: Fix }) {
  const { t } = useTranslation()
  const day = useLongDate()
  return (
    <li className="grid gap-x-6 gap-y-2 border-b border-line py-5 first:pt-1 last:border-b-0 last:pb-1 sm:grid-cols-[minmax(0,1fr)_auto]">
      <div className="min-w-0">
        <h3 className="font-sans text-[0.98rem] font-medium leading-snug tracking-normal text-ink">
          {fix(indicator.label)}
        </h3>
        <p className="mt-1 text-[0.8rem] leading-snug text-quiet">{metaLine(indicator, fix, t)}</p>
      </div>
      <div className="sm:text-right">
        <p className="whitespace-nowrap leading-none">
          <span className="num text-[1.65rem] font-semibold text-ink">{indicatorNumber(indicator)}</span>
          <span className="ml-1.5 text-[0.88rem] text-quiet">{fix(indicator.unit)}</span>
        </p>
        <div className="mt-2 sm:flex sm:justify-end">
          <Change indicator={indicator} />
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[0.8rem] text-quiet sm:col-span-2">
        <span title={fix(indicator.source_title)}>
          <SourceLink href={indicator.source_url}>{hostOf(indicator.source_url)}</SourceLink>
        </span>
        {indicator.source_updated && <span>{t('market.updated', { date: day(indicator.source_updated) })}</span>}
        {indicator.stale && <span className="text-gold-ink">{t('market.stale')}</span>}
      </div>
    </li>
  )
}
