// The top of the report: who and where, Centrix's one note, and a bento of the answers
// (profit, break-even, tax, loan, competitors, the plan). Every figure is the calculators'.

import { CircleCheck, TrendingDown, TriangleAlert } from 'lucide-react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Figure } from '@/components/app/figure'
import { Centrix, CentrixSays, type CentrixMood } from '@/components/brand/centrix'
import { TypeIcon } from '@/components/start/type-icon'
import { rate } from '@/components/taxes/dates'
import { TickMeter } from '@/components/watermelon/credit-usage-card'
import { FundWidget } from '@/components/watermelon/fund-widget'
import type { BusinessView, ScenarioName } from '@/lib/api'
import { scenario, usePlan, useSite } from '@/lib/business'
import { compact, count, number, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { Eyebrow, Tile, useGoTo } from './kit'
import { RADIUS } from './location'
import { verdictOf } from './loan'
import type { Tip } from './money'
import { PdfButton } from './plan'
import { HexMap } from '@/components/map'
import { cheapestOption, currentRegime } from './taxes'

const ORDER: ScenarioName[] = ['bad', 'expected', 'good']

/* ------------------------------------------------------------------ the head */

export function ReportHead({ view, typeName, place, tip }: { view: BusinessView; typeName: string; place: string; tip: Tip }) {
  const { t } = useTranslation()
  const watch = tip.tone === 'watch'
  const mood: CentrixMood = watch ? 'think' : 'happy'
  const go = useGoTo()
  return (
    <header className="grid items-end gap-x-10 gap-y-7 pb-8 pt-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,30rem)] lg:pb-10">
      <div className="min-w-0">
        <p className="flex flex-wrap items-center gap-2 text-[0.84rem] text-quiet">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-wash px-2.5 py-1 font-medium text-brand-ink">
            <CircleCheck className="size-3.5" aria-hidden="true" />
            {t('report.ready')}
          </span>
          <span className="mono text-[0.78rem]">{view.inputs.assumptions.on_date}</span>
        </p>
        <h1 className="mt-4 flex items-center gap-4 text-[clamp(2.1rem,5vw,3.7rem)] font-semibold leading-[1.02] text-ink">
          <span className="hidden size-[0.95em] shrink-0 place-items-center rounded-[0.28em] bg-ink text-brand sm:grid" aria-hidden="true">
            <TypeIcon type={view.business.business_type} className="size-[0.5em]" />
          </span>
          <span className="min-w-0">{typeName}</span>
        </h1>
        {place && <p className="mt-3 text-[1.08rem] text-quiet">{place}</p>}
      </div>

      <section aria-label={t('overview.tip.label')} className="flex items-end gap-3">
        <Centrix mood={mood} size={76} look="right" className="shrink-0" label="Centrix" />
        <CentrixSays tail="left" className="min-w-0 flex-1">
          <p aria-live="polite" className="text-[0.95rem] leading-relaxed text-ink">
            <span
              className={cn(
                'mr-2 inline-flex translate-y-[-1px] items-center gap-1 rounded-full px-2 py-0.5 align-middle text-[0.74rem] font-semibold',
                watch ? 'bg-gold-wash text-gold-ink' : 'bg-profit-wash text-profit',
              )}
            >
              {watch ? <TriangleAlert className="size-3" aria-hidden="true" /> : <CircleCheck className="size-3" aria-hidden="true" />}
              {watch ? t('overview.tip.watch') : t('overview.tip.good')}
            </span>
            {tip.text}
          </p>
          {tip.rest.length > 0 && (
            <button
              type="button"
              onClick={() => go('money')}
              className="mt-2 text-[0.82rem] font-medium text-brand-ink underline decoration-brand/35 underline-offset-4"
            >
              {t('report.tip.more', { n: tip.rest.length })}
            </button>
          )}
        </CentrixSays>
      </section>
    </header>
  )
}

/* ------------------------------------------------------------------ tiles */

function ProfitTile({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [index, setIndex] = useState(1)
  const hasLoan = scenario(view, 'expected').loan_payment > 0
  const items = ORDER.map((name) => {
    const s = scenario(view, name)
    const gain = s.profit_after_loan >= 0
    return {
      id: name,
      label: t(`scenario.${name}`),
      content: (
        <div className="flex h-full flex-col justify-center">
          <p className="flex items-center gap-2 text-[0.88rem] text-white/70">
            <span className={cn('size-2 rounded-full', name === 'expected' ? 'bg-brand' : 'border-[1.5px] border-white/50')} aria-hidden="true" />
            {t(`scenario.${name}`)} · {t('overview.sc.customers', { n: count(s.customers_per_day) })}
          </p>
          <p className="mt-3 flex items-center gap-3">
            {!gain && <TrendingDown className="size-8 text-pomegranate-bright" aria-hidden="true" />}
            <Figure
              value={Math.abs(s.profit_after_loan)}
              lang={lang}
              className={cn('figure text-[clamp(3rem,6.5vw,4.6rem)] font-semibold leading-none', gain ? 'text-white' : 'text-pomegranate-bright')}
              unitClassName="text-white/60 opacity-100"
            />
          </p>
          <p className="mt-4 text-[0.9rem] text-white/60">{t('overview.sc.sales', { amount: compact(s.sales, lang) })}</p>
        </div>
      ),
    }
  })
  return (
    <Tile
      tone="ink"
      className="md:col-span-2 @min-[60rem]:col-span-5 @min-[60rem]:row-span-2"
      caption={hasLoan ? t('overview.hero.afterLoan') : t('overview.hero.afterAll')}
      to="money"
      toLabel={t('report.nav.money')}
    >
      <div aria-hidden="true" className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:radial-gradient(80%_80%_at_100%_100%,#000_0%,transparent_70%)]" />
      <div className="relative flex items-center justify-between gap-3">
        <Eyebrow tone="dark">{t('report.tile.profit')}</Eyebrow>
        <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[0.72rem] text-white/70">{t('report.tile.flick')}</span>
      </div>
      <FundWidget items={items} index={index} onIndexChange={setIndex} height={220} label={t('overview.sc.title')} className="relative my-auto" />
      <ScenarioBars view={view} index={index} onPick={setIndex} />
    </Tile>
  )
}

/** The three scenarios' profit as bars from one zero line: losses run left in red, profits right. */
function ScenarioBars({ view, index, onPick }: { view: BusinessView; index: number; onPick: (index: number) => void }) {
  const { t } = useTranslation()
  const lang = useLang()
  const values = ORDER.map((name) => scenario(view, name).profit_after_loan)
  const low = Math.min(0, ...values)
  const high = Math.max(0, ...values)
  const span = high - low || 1
  const zero = (-low / span) * 100
  return (
    <ul className="relative space-y-1.5 border-t border-white/10 pt-4" aria-label={t('overview.sc.title')}>
      {ORDER.map((name, i) => {
        const value = values[i]
        const width = (Math.abs(value) / span) * 100
        const here = i === index
        return (
          <li key={name}>
            <button
              type="button"
              onClick={() => onPick(i)}
              aria-pressed={here}
              className={cn(
                'grid w-full grid-cols-[5.5rem_minmax(0,1fr)_4.5rem] items-center gap-3 rounded-lg px-1.5 py-1 text-left text-[0.78rem] transition-colors',
                here ? 'bg-white/8 text-white' : 'text-white/55 hover:text-white/80',
              )}
            >
              <span className="truncate">{t(`overview.f.${name}`)}</span>
              <span className="relative h-2" aria-hidden="true">
                <span className="absolute inset-y-[-3px] w-px bg-white/30" style={{ left: `${zero}%` }} />
                <span
                  className={cn('absolute inset-y-0 rounded-full', value < 0 ? 'bg-pomegranate-bright' : 'bg-brand', !here && 'opacity-55')}
                  style={value < 0 ? { right: `${100 - zero}%`, width: `${width}%` } : { left: `${zero}%`, width: `${width}%` }}
                />
              </span>
              <span className={cn('num text-right', here && 'font-semibold')}>{compact(value, lang)}</span>
            </button>
          </li>
        )
      })}
    </ul>
  )
}

function ceiling(value: number): number {
  const step = value <= 40 ? 5 : value <= 120 ? 10 : value <= 400 ? 25 : 100
  return Math.max(step * 2, Math.ceil((value * 1.15) / step) * step)
}

function BreakEvenTile({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const model = view.results.model
  const a = view.inputs.assumptions
  const breakEven = model.break_even_customers_per_day
  const withLoan = model.break_even_with_loan_customers_per_day
  const expected = a.customers_per_day.expected
  const max = ceiling(Math.max(a.customers_per_day.good, expected, withLoan ?? 0, breakEven ?? 0))
  const lossEnd = breakEven ?? max
  const loanEnd = withLoan !== null && breakEven !== null && withLoan > breakEven ? withLoan : lossEnd

  return (
    <Tile
      className="@min-[60rem]:col-span-4"
      caption={
        withLoan !== null && breakEven !== null && withLoan > breakEven + 0.05
          ? t('overview.hero.needLoan', { n: count(Math.ceil(withLoan)) })
          : t('report.tile.breakEvenNote')
      }
      to="money"
      toLabel={t('report.go')}
    >
      <Eyebrow>{t('report.tile.breakEven')}</Eyebrow>
      {breakEven === null ? (
        <p className="mt-3 text-[1rem] leading-relaxed text-loss">{t('overview.hero.never')}</p>
      ) : (
        <p className="mt-3 flex items-baseline gap-2">
          <Figure value={Math.ceil(breakEven)} lang="uz" form="plain" className="figure text-[2.8rem] font-semibold leading-none text-ink" />
          <span className="text-[0.92rem] text-quiet">{t('overview.hero.needUnit')}</span>
        </p>
      )}
      <div className="mt-auto pt-5">
        <TickMeter
          max={max}
          value={expected}
          zones={[
            { until: lossEnd, solid: 'bg-loss', faint: 'bg-loss/15' },
            { until: loanEnd, solid: 'bg-gold', faint: 'bg-gold/20' },
            { until: Infinity, solid: 'bg-profit', faint: 'bg-profit/15' },
          ]}
        />
        <div className="mt-2 flex justify-between text-[0.76rem] text-quiet">
          <span className="num">0</span>
          <span>
            {t('report.tile.youExpect')} <b className="num font-semibold text-ink">{count(expected)}</b>
          </span>
          <span className="num">{count(max)}</span>
        </div>
      </div>
    </Tile>
  )
}

function TaxTile({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const a = view.inputs.assumptions
  const current = currentRegime(view)
  const best = cheapestOption(view)
  const saving = best && best.regime.total < current.total ? current.total - best.regime.total : 0
  const regimes = view.results.tax[a.legal_form].regimes
  const top = Math.max(...regimes.map((r) => r.total), 1)

  return (
    <Tile
      className="@min-[60rem]:col-span-4"
      caption={
        saving > 0 && best ? (
          <span className="text-profit">
            {t('report.tile.taxSave', { amount: compact(saving, lang), regime: t(`regime.${best.regime.regime}`) })}
          </span>
        ) : (
          t('report.tile.taxBest')
        )
      }
      to="taxes"
      toLabel={t('report.go')}
    >
      <div className="flex items-start justify-between gap-3">
        <Eyebrow>{t('report.tile.tax')}</Eyebrow>
        <span className="truncate rounded-full bg-frost px-2.5 py-0.5 text-[0.74rem] font-medium text-ink">
          {t(`taxes.form.${a.legal_form}`)} · {t(`regime.${a.tax_regime}`)}
        </span>
      </div>
      <Figure value={current.total} lang={lang} className="figure mt-3 block text-[2.8rem] font-semibold leading-none text-ink" />
      <ul className="mt-auto space-y-2 pt-5" aria-label={t('taxes.compare.title')}>
        {regimes.map((r) => {
          const mine = r.regime === a.tax_regime
          return (
            <li key={r.regime} className="grid grid-cols-[minmax(0,7.5rem)_minmax(0,1fr)_auto] items-center gap-2.5 text-[0.78rem]">
              <span className={cn('truncate', mine ? 'font-semibold text-ink' : 'text-quiet', !r.available && 'line-through')}>
                {t(`regime.${r.regime}`)}
              </span>
              <span className="h-1.5 overflow-hidden rounded-full bg-frost" aria-hidden="true">
                <span
                  className={cn('block h-full rounded-full', mine ? 'bg-ink' : r.available ? 'bg-brand' : 'bg-ink/15')}
                  style={{ width: `${(r.total / top) * 100}%` }}
                />
              </span>
              <span className={cn('num text-right', mine ? 'font-semibold text-ink' : 'text-quiet')}>{compact(r.total, lang)}</span>
            </li>
          )
        })}
      </ul>
    </Tile>
  )
}

function LoanTile({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const schedule = view.results.model.loan_schedule
  const expected = scenario(view, 'expected')
  if (!schedule) {
    return (
      <Tile className="md:col-span-1 @min-[60rem]:col-span-6" caption={t('report.tile.noLoanNote')} to="loan" toLabel={t('report.go')}>
        <Eyebrow>{t('report.tile.loan')}</Eyebrow>
        <p className="mt-3 font-heading text-[1.6rem] font-semibold text-ink">{t('overview.next.noLoan')}</p>
      </Tile>
    )
  }
  const share = expected.profit_before_loan > 0 ? Math.min(1, expected.loan_payment / expected.profit_before_loan) : 1
  const verdict = verdictOf(expected)
  return (
    <Tile
      className="md:col-span-1 @min-[60rem]:col-span-6"
      caption={t(`report.tile.cover.${verdict}`, { cover: number(expected.payment_cover ?? 0, 1) })}
      to="loan"
      toLabel={t('report.go')}
    >
      <div className="grid gap-5 sm:grid-cols-[auto_minmax(0,1fr)] sm:items-end sm:gap-8">
        <div>
          <Eyebrow>{t('report.tile.loan')}</Eyebrow>
          <p className="mt-3 flex items-baseline gap-2">
            <Figure value={schedule.max_payment} lang={lang} className="figure text-[2.8rem] font-semibold leading-none text-ink" />
            <span className="text-[0.88rem] text-quiet">{t('common.perMonth')}</span>
          </p>
          <p className="num mt-2 text-[0.86rem] text-quiet">
            {t('loanpage.terms', { amount: compact(schedule.amount, lang), term: schedule.term_months, rate: rate(schedule.annual_rate) })}
          </p>
        </div>
        {expected.profit_before_loan > 0 && (
          <figure className="min-w-0">
            <figcaption className="mb-2 text-[0.8rem] text-quiet">{t('report.tile.loanShare')}</figcaption>
            <div className="flex h-2.5 gap-[3px] overflow-hidden rounded-full bg-frost" aria-hidden="true">
              <div className="h-full rounded-l-full bg-rose" style={{ width: `${share * 100}%` }} />
              {share < 1 && <div className="h-full flex-1 rounded-r-full bg-brand" />}
            </div>
            <div className="mt-2 flex flex-wrap justify-between gap-x-4 gap-y-1 text-[0.78rem] text-quiet">
              <span className="flex items-center gap-1.5">
                <span className="size-2 rounded-[2px] bg-rose" aria-hidden="true" />
                {t('loanpage.split.payment')} <b className="num font-semibold text-ink">{percent(share)}</b>
              </span>
              <span className="flex items-center gap-1.5">
                <span className="size-2 rounded-[2px] bg-brand" aria-hidden="true" />
                {t('loanpage.split.left')} <b className="num font-semibold text-ink">{percent(1 - share)}</b>
              </span>
            </div>
          </figure>
        )}
      </div>
    </Tile>
  )
}

function MapTile({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const site = useSite(view.business.id, RADIUS)
  const data = site.data
  const rivals = data?.competitors
  return (
    <Tile
      className="@min-[60rem]:col-span-3 @min-[60rem]:row-span-2"
      panelClassName="p-0 sm:p-0"
      caption={data?.residents ? data.residents.headline : t('report.tile.mapNote')}
      to="location"
      toLabel={t('report.go')}
    >
      <div className="p-5 pb-0 sm:p-6 sm:pb-0">
        <Eyebrow>{t('report.tile.competitors')}</Eyebrow>
        <p className="mt-3 flex items-baseline gap-2">
          <span className="figure text-[2.8rem] font-semibold leading-none text-ink">{rivals ? number(rivals.count) : '—'}</span>
          <span className="text-[0.88rem] text-quiet">{t('report.tile.within', { n: number(data?.radius ?? RADIUS) })}</span>
        </p>
      </div>
      <div className="relative mt-4 flex min-h-[17rem] flex-1 flex-col">
        {data?.point ? (
          <HexMap
            key={lang}
            lang={lang}
            point={data.point}
            site={data}
            radius={data.radius}
            interactive={false}
            controls={false}
            layers={['hexes', 'radius', 'competitors', 'pin']}
            className="absolute inset-0"
          />
        ) : (
          <div className="dotgrid absolute inset-0 bg-cloud" />
        )}
      </div>
    </Tile>
  )
}

function PlanTile({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const plan = usePlan(view.business.id)
  const sections = plan.data?.sections.length ?? 12
  return (
    <Tile className="md:col-span-1 @min-[60rem]:col-span-6" caption={t('report.tile.planNote')} to="plan" toLabel={t('report.plan.read')}>
      <div className="flex items-center gap-5 sm:gap-7">
        <div aria-hidden="true" className="relative h-[7.5rem] w-[5.6rem] shrink-0">
          <span className="absolute inset-0 translate-x-2.5 translate-y-2 rotate-6 rounded-lg border border-line bg-cloud" />
          <span className="absolute inset-0 translate-x-1 translate-y-1 rotate-3 rounded-lg border border-line bg-white" />
          <span className="absolute inset-0 overflow-hidden rounded-lg border border-line bg-white shadow-card">
            <span className="absolute left-2 top-2 size-2.5 rounded-full bg-brand" />
            <span className="absolute left-2 right-5 top-8 h-1.5 rounded-full bg-ink" />
            <span className="absolute left-2 right-8 top-11 h-1 rounded-full bg-ink/25" />
            <span className="absolute inset-x-0 bottom-0 h-8 bg-ink">
              <span className="absolute left-2 top-2.5 h-1 w-5 rounded-full bg-white/50" />
              <span className="absolute left-9 top-2.5 h-1 w-5 rounded-full bg-brand" />
            </span>
          </span>
        </div>
        <div className="min-w-0">
          <Eyebrow>{t('report.tile.plan')}</Eyebrow>
          <p className="mt-2 font-heading text-[1.35rem] font-semibold leading-tight text-ink">{t('report.tile.planTitle', { n: sections })}</p>
          <PdfButton id={view.business.id} lang={lang} className="mt-4 h-11 px-5 text-[0.86rem]" />
        </div>
      </div>
    </Tile>
  )
}

export function Bento({ view }: { view: BusinessView }) {
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 @min-[60rem]:grid-cols-12 @min-[60rem]:gap-4">
      <ProfitTile view={view} />
      <BreakEvenTile view={view} />
      <MapTile view={view} />
      <TaxTile view={view} />
      <LoanTile view={view} />
      <PlanTile view={view} />
    </div>
  )
}
