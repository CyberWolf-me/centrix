// Sources & method: where every figure in the report comes from. The plan's checked facts,
// grouped by the site they were read on, the district statistics with their links, and the three
// steps Centrix takes (read, calculate, check). Nothing here is new data: it is what the plan
// and the market section already hold, gathered in one place.

import { BookOpen, Calculator, Globe, ShieldCheck } from 'lucide-react'
import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { SourceLink } from '@/components/app/parts'
import { IndicatorRow } from '@/components/market/indicators'
import { Skeleton } from '@/components/ui/skeleton'
import type { BusinessView, Fact } from '@/lib/api'
import { useMarket, usePlan } from '@/lib/business'
import { number, tidy } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { SectionHead, useGoTo, Window } from './kit'
import { factValue, hostOf } from './plan'

const same = (text: string) => text

function Stat({ value, label }: { value: number | null; label: string }) {
  return (
    <div className="rounded-[18px] border border-line bg-white px-5 py-4">
      <p className="figure text-[2.2rem] font-semibold leading-none text-ink">{value === null ? '—' : number(value)}</p>
      <p className="mt-2 text-[0.86rem] text-quiet">{label}</p>
    </div>
  )
}

export function SourcesView({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const go = useGoTo()
  const fix = lang === 'uz' ? tidy : same
  const plan = usePlan(view.business.id)
  const market = useMarket(view.business.id)
  const facts = plan.data?.facts
  const indicators = market.data?.indicators ?? []

  // The plan's facts, by the site they were read on, the site with most facts first.
  const groups = useMemo(() => {
    const bySite = new Map<string, { site: string; url: string; title: string; facts: Fact[] }>()
    for (const fact of facts ?? []) {
      const site = hostOf(fact.source_url)
      const group = bySite.get(site) ?? { site, url: fact.source_url, title: fact.source_title ?? site, facts: [] }
      group.facts.push(fact)
      bySite.set(site, group)
    }
    return [...bySite.values()].sort((a, b) => b.facts.length - a.facts.length)
  }, [facts])
  const sites = new Set([...groups.map((g) => g.site), ...indicators.map((i) => hostOf(i.source_url))])

  const steps = [
    { icon: BookOpen, key: 'step1' },
    { icon: Calculator, key: 'step2' },
    { icon: ShieldCheck, key: 'step3' },
  ] as const

  return (
    <>
      <SectionHead
        icon={<ShieldCheck />}
        kicker={t('report.nav.sources')}
        title={t('report.sources.title')}
        lead={t('report.sources.lead')}
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Stat value={facts ? facts.length : null} label={t('report.sources.checked')} />
        <Stat value={facts || market.data ? sites.size : null} label={t('report.sources.sites')} />
        <Stat value={market.data ? indicators.length : null} label={t('report.sources.official')} />
      </div>

      <Window title={t('report.sources.method')} icon={<Globe />} className="mt-6">
        <ol className="grid gap-6 md:grid-cols-3 md:gap-8">
          {steps.map(({ icon: Icon, key }, index) => (
            <li key={key} className="min-w-0">
              <p className="flex items-center gap-2.5">
                <span className="grid size-8 place-items-center rounded-[10px] bg-ink text-brand [&_svg]:size-4" aria-hidden="true">
                  <Icon />
                </span>
                <span className="num text-[0.8rem] text-quiet">{String(index + 1).padStart(2, '0')}</span>
              </p>
              <h3 className="mt-3 font-heading text-[1.05rem] font-semibold text-ink">{t(`report.sources.${key}.title`)}</h3>
              <p className="mt-1.5 text-[0.92rem] leading-relaxed text-quiet">{t(`report.sources.${key}.text`)}</p>
            </li>
          ))}
        </ol>
      </Window>

      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        <Window
          title={t('report.sources.facts')}
          icon={<ShieldCheck />}
          status={facts && <span className="num text-[0.8rem] text-quiet">{number(facts.length)}</span>}
        >
          {!plan.data ? (
            <Skeleton className="h-56 rounded-xl" />
          ) : groups.length === 0 ? (
            <div className="flex flex-col items-start gap-3">
              <p className="text-[0.95rem] text-quiet">{t('report.sources.none')}</p>
              <button
                type="button"
                onClick={() => go('plan')}
                className="text-[0.9rem] font-medium text-brand-ink underline decoration-brand/35 underline-offset-4"
              >
                {t('report.sources.open')}
              </button>
            </div>
          ) : (
            <div className="space-y-6">
              {groups.map((group) => (
                <section key={group.site} aria-label={group.site}>
                  <p className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-b-[1.5px] border-ink pb-2 text-[0.86rem]">
                    <SourceLink href={group.url}>{group.site}</SourceLink>
                    <span className="num text-quiet">{number(group.facts.length)}</span>
                  </p>
                  <ul>
                    {group.facts.map((fact, index) => (
                      <li key={index} className="grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-6 border-b border-line py-2.5 last:border-b-0">
                        <span className="min-w-0 text-[0.92rem] text-ink">{fix(fact.label)}</span>
                        <span className="num text-[0.95rem] font-semibold text-ink">{factValue(fact, lang, fix)}</span>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </Window>

        <Window title={t('report.sources.stats')} icon={<Globe />}>
          {!market.data ? (
            <Skeleton className="h-56 rounded-xl" />
          ) : indicators.length === 0 ? (
            <p className="text-[0.95rem] text-quiet">{t('report.sources.none')}</p>
          ) : (
            <ul>
              {indicators.map((indicator) => (
                <IndicatorRow key={indicator.key} indicator={indicator} fix={fix} />
              ))}
            </ul>
          )}
        </Window>
      </div>
    </>
  )
}
