// "How do my assumptions compare": the owner's figures on the team's typical ranges.

import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { Figure } from '@/components/app/figure'
import { Notice, Why } from '@/components/app/parts'
import { Card } from './card'
import { FigureSources } from './figure-sources'
import type { BusinessView, Lang } from '@/lib/api'
import { compactParts, count } from '@/lib/format'
import { RangeBar, RangeLegend } from './range'

type Verdict = 'below' | 'atLow' | 'within' | 'atHigh' | 'above'

function verdict(value: number, low: number, high: number): Verdict {
  const near = (a: number, b: number) => Math.abs(a - b) <= Math.max(1e-9, Math.abs(b) * 0.005)
  if (near(value, low)) return 'atLow'
  if (near(value, high)) return 'atHigh'
  if (value < low) return 'below'
  if (value > high) return 'above'
  return 'within'
}

/** "60 ming", "350 mln": the scale word kept, the currency left to the row's own figure. */
function short(value: number, lang: Lang): string {
  const { text, unit } = compactParts(value, lang)
  return `${text} ${unit.replace(/\s*(UZS|so‘m|сум)$/, '')}`.trim()
}

interface Item {
  key: string
  label: string
  value: number
  low: number
  typical: number | null
  high: number
  money: boolean
}

export function Benchmark({ view, lang, businessId }: { view: BusinessView; lang: Lang; businessId: string }) {
  // A kind the owner named has no typical ranges: each figure says where it comes from instead.
  if (view.business.custom) return <FigureSources view={view} lang={lang} businessId={businessId} />
  return <Ranges view={view} lang={lang} businessId={businessId} />
}

function Ranges({ view, lang, businessId }: { view: BusinessView; lang: Lang; businessId: string }) {
  const { t } = useTranslation()
  const bench = view.results.benchmark
  const a = view.inputs.assumptions
  const startup = bench.startup_cost

  const items: Item[] = [
    {
      key: 'customers',
      label: t('market.bench.customers'),
      value: a.customers_per_day.expected,
      low: bench.customers_per_day[0],
      typical: bench.customers_per_day[1],
      high: bench.customers_per_day[2],
      money: false,
    },
    {
      key: 'check',
      label: t('market.bench.check'),
      value: a.avg_check,
      low: bench.avg_check[0],
      typical: bench.avg_check[1],
      high: bench.avg_check[2],
      money: true,
    },
    ...(startup && view.results.model.funding.startup_total > 0
      ? [
          {
            key: 'startup',
            label: t('market.bench.startup'),
            value: view.results.model.funding.startup_total,
            low: startup.low,
            typical: null,
            high: startup.high,
            money: true,
          },
        ]
      : []),
  ]

  const outside = items.some((item) => {
    const v = verdict(item.value, item.low, item.high)
    return v === 'below' || v === 'above'
  })
  const level = t(`market.confidence.${bench.confidence}`, { defaultValue: bench.confidence })

  return (
    <Card
      title={t('market.bench.title')}
      hint={t('market.bench.hint')}
      action={<Why>{t('market.bench.why')}</Why>}
    >
      <RangeLegend
        range={t('market.bench.range')}
        typical={t('market.bench.typical')}
        you={t('market.bench.you')}
      />

      <ul className="mt-4 border-t border-line">
        {items.map((item) => {
          const format = (value: number) => (item.money ? short(value, lang) : count(value))
          const v = verdict(item.value, item.low, item.high)
          const range = `${format(item.low)} – ${format(item.high)}`
          return (
            <li
              key={item.key}
              className="grid gap-x-12 gap-y-5 border-b border-line py-7 last:border-b-0 last:pb-1 md:grid-cols-[15rem_minmax(0,1fr)] md:items-center"
            >
              <div>
                <h3 className="font-sans text-[0.92rem] font-medium tracking-normal text-quiet">{item.label}</h3>
                <p className="mt-1.5 leading-none">
                  {item.money ? (
                    <Figure value={item.value} lang={lang} className="text-[1.8rem] font-semibold text-ink" />
                  ) : (
                    <Figure value={item.value} lang={lang} form="plain" className="text-[1.8rem] font-semibold text-ink" />
                  )}
                </p>
                <p className="mt-2 text-[0.88rem] font-medium text-ink">{t(`market.bench.${v}`)}</p>
                <p className="mt-0.5 text-[0.8rem] text-quiet">
                  {t('market.bench.range')}: <span className="num">{range}</span>
                  {item.typical !== null && (
                    <>
                      {' · '}
                      {t('market.bench.typical')} <span className="num">{format(item.typical)}</span>
                    </>
                  )}
                </p>
              </div>
              <RangeBar
                low={item.low}
                typical={item.typical}
                high={item.high}
                value={item.value}
                format={format}
                youLabel={t('market.bench.you')}
                label={`${item.label}: ${format(item.value)}, ${t(`market.bench.${v}`)} (${range})`}
              />
            </li>
          )
        })}
      </ul>

      {outside && <p className="mt-5 max-w-[70ch] text-[0.9rem] leading-relaxed text-ink">{t('market.bench.outside')}</p>}

      <Notice level="info" className="mt-6">
        <p>{t('market.bench.note', { level })}</p>
        {startup && (
          <p className="mt-1 text-[0.85rem] text-quiet">
            {t('market.bench.startup')}: {startup.source}
          </p>
        )}
      </Notice>

      <Link
        to={`/b/${businessId}`}
        className="mt-6 inline-flex h-11 items-center rounded-full bg-brand-wash px-5 text-[0.92rem] font-semibold text-brand-ink transition-colors hover:bg-brand hover:text-white"
      >
        {t('market.bench.change')}
      </Link>
    </Card>
  )
}
