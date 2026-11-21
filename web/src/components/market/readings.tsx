// Two plain readings worked out from the official figures on the page. Arithmetic, not forecasts.

import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Figure } from '@/components/app/figure'
import { Why } from '@/components/app/parts'
import { Card } from './card'
import type { Indicator, Lang } from '@/lib/api'
import { compact, money, number, percent } from '@/lib/format'

const WORKING_DAYS = 22

function Reading({
  title,
  why,
  children,
}: {
  title: string
  why: ReactNode
  children: ReactNode
}) {
  return (
    <div className="flex flex-col py-6 first:pt-0 last:pb-0 md:py-0 md:first:pr-10 md:last:pl-10">
      <div className="flex items-start justify-between gap-4">
        <h3 className="max-w-[30ch] font-sans text-[0.95rem] font-medium leading-snug tracking-normal text-quiet">
          {title}
        </h3>
        <Why>{why}</Why>
      </div>
      {children}
    </div>
  )
}

export function Readings({
  indicators,
  check,
  lang,
}: {
  indicators: Indicator[]
  check: number
  lang: Lang
}) {
  const { t } = useTranslation()
  const find = (key: Indicator['key']) => indicators.find((item) => item.key === key)
  const catering = find('catering')
  const population = find('population')
  const wages = find('wages')

  const perHead =
    catering && population && population.value_full > 0 ? catering.value_full / population.value_full / 12 : null
  const daily = wages && wages.value_full > 0 ? wages.value_full / WORKING_DAYS : null
  const share = daily && check > 0 ? check / daily : null
  const pct = share === null ? '' : percent(share, share < 0.1 ? 1 : 0)

  if (perHead === null && share === null) return null

  return (
    <Card title={t('market.derived.title')} hint={t('market.derived.hint')}>
      <div className="grid divide-y divide-line md:grid-cols-2 md:divide-x md:divide-y-0">
        {perHead !== null && catering && population && (
          <Reading
            title={t('market.perHead.label')}
            why={t('market.perHead.why', {
              total: compact(catering.value_full, lang),
              year1: catering.period,
              people: number(population.value_full),
              year2: population.period,
              result: money(perHead, lang),
            })}
          >
            <p className="mt-5 leading-none">
              <Figure value={perHead} lang={lang} className="text-[2.6rem] font-semibold text-ink" />
            </p>
            <p className="mt-4 max-w-[46ch] text-[0.92rem] leading-relaxed text-quiet">{t('market.perHead.text')}</p>
          </Reading>
        )}
        {share !== null && daily !== null && wages && (
          <Reading
            title={t('market.wage.label')}
            why={t('market.wage.why', {
              wage: money(wages.value_full, lang),
              year: wages.period,
              daily: money(daily, lang),
              check: money(check, lang),
              pct,
            })}
          >
            <p className="num mt-5 text-[2.6rem] font-semibold leading-none text-ink">{pct}</p>
            <div className="mt-5" aria-hidden="true">
              <div className="relative h-3 overflow-hidden rounded-full bg-ink/[0.07]">
                <div
                  className="absolute inset-y-0 left-0 rounded-full bg-brand transition-[width] duration-500"
                  style={{ width: `${Math.max(1.5, Math.min(1, share) * 100)}%` }}
                />
              </div>
              <div className="mt-2 flex justify-between gap-4 text-[0.8rem] text-quiet">
                <span>
                  {t('market.wage.check')} <span className="num font-medium text-ink">{money(check, lang)}</span>
                </span>
                <span className="text-right">
                  {t('market.wage.day')} <span className="num font-medium text-ink">{money(daily, lang)}</span>
                </span>
              </div>
            </div>
            <p className="mt-4 max-w-[46ch] text-[0.92rem] leading-relaxed text-quiet">
              {t('market.wage.text', { daily: money(daily, lang), check: money(check, lang), pct })}
            </p>
          </Reading>
        )}
      </div>
    </Card>
  )
}
