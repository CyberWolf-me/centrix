// Money: the line of customers a day, the three scenarios, where a month's revenue goes, and
// every assumption, editable. A change goes to the server, which works everything out again;
// nothing is calculated here beyond laying the server's figures out.

import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Figure } from '@/components/app/figure'
import { Notice, Why } from '@/components/app/parts'
import { Scale, ScaleLegend } from '@/components/app/scale'
import { codedText } from '@/components/taxes/dates'
import { BudgetCard, type BudgetPart } from '@/components/watermelon/budget-card'
import type { Assumptions, BusinessView, ScenarioName } from '@/lib/api'
import { scenario, usePatchInputs } from '@/lib/business'
import { compact, count, number, parseNumber, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { ICONS, SectionHead, Window } from './kit'

const SCENARIOS: ScenarioName[] = ['bad', 'expected', 'good']

/* ------------------------------------------------------------------ Centrix's note */

export interface Tip {
  tone: 'watch' | 'good'
  text: string
  rest: string[]
}

/**
 * The one thing Centrix says first: the most important warning the calculators raised, or, when
 * there is none, how far the expected day is above break-even. The wording is the server's (risk.*).
 */
export function useTip(view: BusinessView, customers: number): Tip {
  const { t, i18n } = useTranslation()
  const lang = useLang()
  const model = view.results.model
  const year = Number(view.inputs.assumptions.on_date.slice(0, 4))
  const breakEven = model.break_even_customers_per_day
  const need = model.break_even_with_loan_customers_per_day ?? breakEven

  // No loan but a funding gap: the gap comes with how many banks would lend it.
  const loans = view.results.loans
  const lenders = loans?.for_gap ? loans.results.filter((p) => p.eligible).length : 0
  const warnings = model.warnings
    .filter((w) => i18n.exists(`risk.${w.code}`))
    .map((w) =>
      w.code === 'funding_gap' && lenders > 0
        ? t('overview.tip.gapBanks', { gap: compact(Number(w.params.gap), lang), n: lenders })
        : codedText(`risk.${w.code}`, w.params, t, lang, year),
    )
  const unique = [...new Set(warnings)]

  if (breakEven === null || need === null) return { tone: 'watch', text: t('scale.neverBreaksEven'), rest: unique }
  if (customers < need) {
    return {
      tone: 'watch',
      text: t('risk.below_break_even', { expected: count(customers), need: number(need, 1) }),
      rest: unique,
    }
  }
  if (unique.length) return { tone: 'watch', text: unique[0], rest: unique.slice(1) }
  return {
    tone: 'good',
    text: t('risk.safety_margin', {
      expected: count(customers),
      need: number(need, 1),
      margin: percent(customers / need - 1),
    }),
    rest: [],
  }
}

/* ------------------------------------------------------------------ scenarios */

function Scenarios({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  return (
    <dl className="grid gap-3 sm:grid-cols-3">
      {SCENARIOS.map((name) => {
        const s = scenario(view, name)
        const gain = s.profit_after_loan >= 0
        const main = name === 'expected'
        return (
          <div
            key={name}
            className={cn(
              'rounded-2xl border px-4 py-4 sm:px-5',
              main ? 'border-ink/12 bg-white shadow-card' : 'border-line bg-cloud',
            )}
          >
            <dt className="flex items-center justify-between gap-2 text-[0.88rem]">
              <span className={cn('flex items-center gap-2', main ? 'font-semibold text-ink' : 'text-quiet')}>
                <span
                  aria-hidden="true"
                  className={cn('size-2.5 rounded-full', main ? 'bg-ink' : 'border-[2px] border-ink/30 bg-white')}
                />
                {t(`scenario.${name}`)}
              </span>
              <span className="num text-[0.8rem] text-quiet">{t('overview.sc.customers', { n: count(s.customers_per_day) })}</span>
            </dt>
            <dd className="mt-3">
              <span className="flex items-baseline gap-2">
                <Figure
                  value={s.profit_after_loan}
                  lang={lang}
                  className={cn(
                    'figure font-semibold leading-none',
                    main ? 'text-[2rem]' : 'text-[1.6rem]',
                    gain ? 'text-profit' : 'text-loss',
                  )}
                />
                <span className={cn('text-[0.82rem] font-medium', gain ? 'text-profit' : 'text-loss')}>
                  {gain ? t('overview.sc.profit') : t('overview.sc.loss')}
                </span>
              </span>
              <p className="mt-1.5 text-[0.82rem] text-quiet">{t('overview.sc.sales', { amount: compact(s.sales, lang) })}</p>
            </dd>
          </div>
        )
      })}
    </dl>
  )
}

/* ------------------------------------------------------------------ the month */

function ScenarioSwitch({ value, onChange }: { value: ScenarioName; onChange: (name: ScenarioName) => void }) {
  const { t } = useTranslation()
  return (
    <div role="group" aria-label={t('overview.month.scenario')} className="inline-flex rounded-full bg-frost p-1 text-[0.8rem]">
      {SCENARIOS.map((key) => (
        <button
          key={key}
          type="button"
          aria-pressed={value === key}
          onClick={() => onChange(key)}
          className={cn(
            'rounded-full px-3 py-1 font-medium transition-colors',
            value === key ? 'bg-white text-ink shadow-card' : 'text-quiet hover:text-ink',
          )}
        >
          {t(`overview.f.${key}`)}
        </button>
      ))}
    </div>
  )
}

/** Where a month's revenue goes, on the Watermelon budget card. */
function Month({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [name, setName] = useState<ScenarioName>('expected')
  const s = scenario(view, name)
  const profit = s.profit_after_loan
  const parts: BudgetPart[] = [
    { key: 'cogs', amount: s.cost_of_goods, swatch: 'bg-ink' },
    { key: 'payroll', amount: s.payroll, swatch: 'bg-ink/60' },
    { key: 'rent', amount: s.rent_and_other, swatch: 'bg-ink/35' },
    { key: 'taxes', amount: s.taxes, swatch: 'bg-brand' },
    ...(s.loan_payment > 0 ? [{ key: 'loan', amount: s.loan_payment, swatch: 'bg-violet' }] : []),
  ].map((part) => ({ ...part, label: t(`overview.month.${part.key}`), shown: compact(part.amount, lang) }))
  const spent = parts.reduce((sum, part) => sum + part.amount, 0)
  const funding = view.results.model.funding
  const payback = view.results.model.payback_months

  return (
    <BudgetCard
      eyebrow={t('overview.month.sales')}
      control={<ScenarioSwitch value={name} onChange={setName} />}
      total={
        <Figure value={s.sales} lang={lang} className="figure text-[clamp(2.4rem,5vw,3.4rem)] font-semibold leading-none text-ink" />
      }
      usedLabel={t('report.money.costs')}
      usedTitle={t('report.money.costsTake')}
      used={<Figure value={spent} lang={lang} />}
      usedShare={s.sales > 0 ? spent / s.sales : 1}
      usedShareText={percent(s.sales > 0 ? spent / s.sales : 1)}
      leftLabel={profit >= 0 ? t('overview.month.profit') : t('overview.month.loss')}
      left={<Figure value={Math.abs(profit)} lang={lang} />}
      leftTone={profit >= 0 ? 'gain' : 'loss'}
      breakdownLabel={t('overview.month.title')}
      parts={parts}
      footer={
        <dl className="grid grid-cols-3 gap-3 border-t border-dashed border-line pt-5 text-[0.8rem]">
          <div>
            <dt className="text-quiet">{t('overview.facts.startup')}</dt>
            <dd className="num mt-1 text-[0.98rem] font-medium text-ink">{compact(funding.startup_total, lang)}</dd>
          </div>
          <div>
            <dt className="text-quiet">{t('overview.facts.ownShare')}</dt>
            <dd className="num mt-1 text-[0.98rem] font-medium text-ink">{percent(funding.own_share, 1)}</dd>
          </div>
          <div>
            <dt className="text-quiet">{t('overview.facts.payback')}</dt>
            <dd className="num mt-1 text-[0.98rem] font-medium text-ink">
              {payback === null ? t('overview.facts.never') : t('overview.facts.paybackValue', { n: number(payback, 1) })}
            </dd>
          </div>
        </dl>
      }
    />
  )
}

/* ------------------------------------------------------------------ the assumptions */

/** One editable figure. Saves on Enter or when focus leaves. */
function Entry({
  label,
  value,
  unit,
  scale = 1,
  decimals = 0,
  onCommit,
  narrow,
}: {
  label: string
  value: number
  unit?: string
  /** What one typed unit is worth: 0.01 for a percentage. */
  scale?: number
  decimals?: number
  onCommit: (value: number) => void
  narrow?: boolean
}) {
  const [draft, setDraft] = useState<string | null>(null)
  const shown = number(value / scale, decimals).replace(/[.,]0+$/, '')
  const text = draft ?? shown

  const commit = () => {
    if (draft === null) return
    const parsed = parseNumber(draft)
    setDraft(null)
    if (parsed !== null && parsed >= 0 && Math.abs(parsed * scale - value) > 1e-9) onCommit(parsed * scale)
  }

  return (
    <label className="ml-auto flex items-center gap-2">
      <span className="sr-only">{label}</span>
      <input
        inputMode="decimal"
        autoComplete="off"
        value={text}
        onFocus={(event) => event.currentTarget.select()}
        onChange={(event) => setDraft(event.target.value)}
        onBlur={commit}
        onKeyDown={(event) => {
          if (event.key === 'Enter') event.currentTarget.blur()
          if (event.key === 'Escape') setDraft(null)
        }}
        className={cn(
          'num h-10 rounded-xl border border-line bg-cloud px-3 text-right text-[0.98rem] font-semibold text-ink outline-none transition-[border-color,background-color,box-shadow] hover:border-violet/40 hover:bg-white focus-visible:border-violet focus-visible:bg-white focus-visible:ring-4 focus-visible:ring-violet/15',
          narrow ? 'w-[4.25rem]' : 'w-[9.5rem] sm:w-40',
        )}
      />
      {unit !== undefined && <span className="w-12 text-[0.8rem] text-quiet">{unit}</span>}
    </label>
  )
}

function Line({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-b border-line py-2.5 last:border-b-0">
      <span className="text-[0.93rem] text-ink">{name}</span>
      {children}
    </div>
  )
}

function Ledger({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const patch = usePatchInputs(view.business.id)
  const a = view.inputs.assumptions
  const set = (changes: Partial<Assumptions> | Record<string, unknown>) => patch.mutate({ assumptions: changes })
  const som = t('overview.unit.som')

  return (
    <Window
      title={t('overview.ledger.title')}
      icon={<ICONS.Sparkles />}
      status={
        <span
          aria-live="polite"
          className={cn(
            'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[0.75rem] font-medium',
            patch.isPending ? 'bg-violet-wash text-violet-ink' : 'bg-brand-wash text-brand-ink',
          )}
        >
          <span className={cn('size-1.5 rounded-full', patch.isPending ? 'animate-pulse bg-violet' : 'bg-brand')} aria-hidden="true" />
          {patch.isPending ? t('overview.ledger.saving') : t('report.money.live')}
        </span>
      }
      bodyClassName="pt-4 sm:pt-5"
    >
      <p className="mb-3 text-[0.88rem] leading-relaxed text-quiet">{t('overview.ledger.hint')}</p>
      {view.inputs_source === 'defaults' && (
        <Notice level="info" className="mb-3">
          {t('overview.ledger.defaults')}
        </Notice>
      )}
      <div className={cn('transition-opacity', patch.isPending && 'opacity-60')} aria-busy={patch.isPending}>
        <Line name={t('overview.f.check')}>
          <Entry label={t('overview.f.check')} value={a.avg_check} unit={som} onCommit={(v) => set({ avg_check: Math.round(v) })} />
        </Line>
        <Line name={t('overview.f.customers')}>
          <div className="ml-auto flex items-end gap-1.5">
            {SCENARIOS.map((key) => (
              <div key={key} className="text-center">
                <p className="mb-1 text-[0.72rem] text-quiet">{t(`overview.f.${key}`)}</p>
                <Entry
                  narrow
                  label={`${t('overview.f.customers')}: ${t(`overview.f.${key}`)}`}
                  value={a.customers_per_day[key]}
                  onCommit={(v) => {
                    const next = { ...a.customers_per_day, [key]: Math.max(1, Math.round(v)) }
                    // The three days must stay in order, so neighbours give way.
                    if (key === 'good') next.expected = Math.min(next.expected, next.good)
                    if (key === 'bad') next.expected = Math.max(next.expected, next.bad)
                    next.bad = Math.min(next.bad, next.expected)
                    next.good = Math.max(next.good, next.expected)
                    set({ customers_per_day: next })
                  }}
                />
              </div>
            ))}
            <span className="w-12" />
          </div>
        </Line>
        <Line name={t('overview.f.days')}>
          <Entry
            label={t('overview.f.days')}
            value={a.open_days_per_month}
            unit={t('overview.unit.days')}
            onCommit={(v) => set({ open_days_per_month: Math.min(31, Math.max(1, Math.round(v))) })}
          />
        </Line>
        <Line name={t('overview.f.cogs')}>
          <Entry
            label={t('overview.f.cogs')}
            value={a.cogs_share}
            scale={0.01}
            decimals={1}
            unit="%"
            onCommit={(v) => set({ cogs_share: Math.min(0.99, v) })}
          />
        </Line>
        <Line name={t('overview.f.payroll')}>
          <Entry label={t('overview.f.payroll')} value={a.monthly_payroll} unit={som} onCommit={(v) => set({ monthly_payroll: Math.round(v) })} />
        </Line>
        <Line name={t('overview.f.employees')}>
          <Entry
            label={t('overview.f.employees')}
            value={a.employees}
            unit={t('overview.unit.people')}
            onCommit={(v) => set({ employees: Math.min(500, Math.round(v)) })}
          />
        </Line>
        <Line name={t('overview.f.rent')}>
          <Entry label={t('overview.f.rent')} value={a.monthly_rent} unit={som} onCommit={(v) => set({ monthly_rent: Math.round(v) })} />
        </Line>
        <Line name={t('overview.f.other')}>
          <Entry
            label={t('overview.f.other')}
            value={a.monthly_other_costs}
            unit={som}
            onCommit={(v) => set({ monthly_other_costs: Math.round(v) })}
          />
        </Line>
        <Line name={t('overview.f.own')}>
          <Entry label={t('overview.f.own')} value={a.own_funds} unit={som} onCommit={(v) => set({ own_funds: Math.round(v) })} />
        </Line>
      </div>
      <p aria-live="polite" className="min-h-0 empty:hidden">
        {patch.isError && <span className="mt-3 block text-sm text-loss">{t('overview.ledger.failed')}</span>}
      </p>
    </Window>
  )
}

/* ------------------------------------------------------------------ the section */

export function MoneySection({ view, number: n }: { view: BusinessView; number: number }) {
  const { t } = useTranslation()
  const patch = usePatchInputs(view.business.id)
  const model = view.results.model
  const a = view.inputs.assumptions
  const expected = scenario(view, 'expected')

  // Centrix moves at once; the server is asked only when the hand rests.
  const [dragged, setDragged] = useState<number | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  useEffect(() => () => clearTimeout(timer.current), [])
  // A new saved value replaces whatever the hand was showing.
  const [saved, setSaved] = useState(a.customers_per_day.expected)
  if (saved !== a.customers_per_day.expected) {
    setSaved(a.customers_per_day.expected)
    setDragged(null)
  }

  const moveExpected = (value: number) => {
    setDragged(value)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      patch.mutate({
        assumptions: {
          customers_per_day: {
            bad: Math.min(a.customers_per_day.bad, value),
            expected: value,
            good: Math.max(a.customers_per_day.good, value),
          },
        },
      })
    }, 280)
  }
  const customers = dragged ?? a.customers_per_day.expected

  return (
    <>
      <SectionHead number={n} icon={<ICONS.Wallet />} kicker={t('report.nav.money')} title={t('report.money.title')} lead={t('report.money.lead')} />

      <Window
        title={t('overview.scale.title')}
        icon={<ICONS.Sparkles />}
        status={<Why>{t('overview.scale.why')}</Why>}
        bodyClassName="pt-4"
      >
        <p className="text-[0.88rem] text-quiet">{t('overview.scale.hint')}</p>
        <Scale
          className="mt-2"
          breakEven={model.break_even_customers_per_day}
          breakEvenWithLoan={model.break_even_with_loan_customers_per_day}
          bad={Math.min(a.customers_per_day.bad, customers)}
          expected={customers}
          good={Math.max(a.customers_per_day.good, customers)}
          onExpected={moveExpected}
        />
        <ScaleLegend withLoan={expected.loan_payment > 0} />
        <div className="mt-6 border-t border-line pt-6">
          <h3 className="sr-only">{t('overview.sc.title')}</h3>
          <Scenarios view={view} />
        </div>
      </Window>

      <div className="mt-6 grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Month view={view} />
        <Ledger view={view} />
      </div>
    </>
  )
}

