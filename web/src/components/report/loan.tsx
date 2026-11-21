// Loan: the monthly payment and whether the business can carry it, the terms to play with, the
// debt month by month, where the money comes from, and the banks' products. The schedule and
// every sum are the loan calculator's.

import { CircleAlert, CircleCheck, LoaderCircle, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Figure } from '@/components/app/figure'
import { Why } from '@/components/app/parts'
import { DebtCharts } from '@/components/loan/charts'
import { LoanControls } from '@/components/loan/controls'
import { EmptyLoan } from '@/components/loan/empty'
import { Funding } from '@/components/loan/funding'
import { EnoughMoney, GapLoan } from '@/components/loan/gap'
import { ProductList } from '@/components/loan/products'
import { rate, shortDate } from '@/components/taxes/dates'
import type { BusinessView, LoanSchedule, Scenario } from '@/lib/api'
import { scenario, usePatchInputs } from '@/lib/business'
import { compact, number, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { ICONS, SectionHead } from './kit'

export type Verdict = 'good' | 'tight' | 'bad' | 'none'

// We call 1.2 times the payment comfortable; see loan.dscr_note.
const COMFORT = 1.2

export function verdictOf(s: Scenario): Verdict {
  if (s.payment_cover === null || s.profit_before_loan <= 0) return 'none'
  if (s.payment_cover >= COMFORT) return 'good'
  if (s.payment_cover >= 1) return 'tight'
  return 'bad'
}

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-[0.84rem] text-white/60">{label}</dt>
      <dd className="figure mt-2 text-[clamp(1.45rem,2.4vw,1.85rem)] font-semibold leading-none text-white">{children}</dd>
    </div>
  )
}

/** The answer: what it costs each month, in all, and whether the business can carry it. */
function LoanLead({ schedule, expected, bad }: { schedule: LoanSchedule; expected: Scenario; bad: Scenario }) {
  const { t } = useTranslation()
  const lang = useLang()
  const verdict = verdictOf(expected)
  const falling = schedule.method === 'differentiated'
  const share = expected.profit_before_loan > 0 ? Math.min(1, expected.loan_payment / expected.profit_before_loan) : 1
  const look = {
    good: { icon: CircleCheck, mark: 'text-mint-bright' },
    tight: { icon: TriangleAlert, mark: 'text-gold' },
    bad: { icon: CircleAlert, mark: 'text-pomegranate-bright' },
    none: { icon: CircleAlert, mark: 'text-pomegranate-bright' },
  }[verdict]
  const Icon = look.icon
  const badMonthFails = verdict !== 'bad' && verdict !== 'none' && bad.payment_cover !== null && bad.payment_cover < 1

  return (
    <section className="relative overflow-hidden rounded-[22px] bg-ink p-6 text-white shadow-panel sm:p-9">
      <div className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:radial-gradient(110%_90%_at_100%_0%,#000_5%,transparent_70%)]" />
      <div className="relative grid gap-8 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:gap-12">
        <div>
          <div className="flex items-center justify-between gap-4">
            <p className="text-[0.95rem] text-white/65">{falling ? t('loanpage.payment.first') : t('loan.payment')}</p>
            <Why tone="dark">
              {t('loanpage.why.payment', {
                method: t(`method.${schedule.method}`),
                rate: rate(schedule.annual_rate),
                term: schedule.term_months,
                ear: percent(schedule.effective_annual_rate, 1),
              })}
            </Why>
          </div>
          <Figure
            value={schedule.max_payment}
            lang={lang}
            className="figure mt-4 block text-[clamp(2.6rem,6vw,4.2rem)] font-semibold leading-[0.95] text-white"
          />
          <p className="num mt-5 text-[1rem] text-white/80">
            {t('loanpage.terms', { amount: compact(schedule.amount, lang), term: schedule.term_months, rate: rate(schedule.annual_rate) })}
          </p>
          {falling && <p className="mt-1.5 text-[0.9rem] text-white/55">{t('loanpage.payment.falls')}</p>}
          {schedule.grace_months > 0 && (
            <p className="mt-1.5 text-[0.9rem] text-white/55">
              {t('loanpage.grace', { n: schedule.grace_months, amount: compact(schedule.grace_payment, lang) })}
            </p>
          )}
        </div>

        <dl className="grid grid-cols-2 content-start gap-x-6 gap-y-7 border-t border-white/12 pt-7 lg:border-l lg:border-t-0 lg:pl-12 lg:pt-1">
          <Stat label={t('loan.interest')}>
            <Figure value={schedule.total_interest} lang={lang} />
          </Stat>
          <Stat label={t('loan.total')}>
            <Figure value={schedule.total_paid} lang={lang} />
          </Stat>
          <div className="col-span-2">
            <dt className="text-[0.84rem] text-white/60">{t('loanpage.ear')}</dt>
            <dd className="num mt-1 text-[1.05rem] text-white/85">{percent(schedule.effective_annual_rate, 1)}</dd>
          </div>
        </dl>
      </div>

      <div className="relative mt-8 border-t border-white/12 pt-7">
        <div className="flex flex-col items-start gap-3 sm:flex-row sm:justify-between sm:gap-4">
          <p className="flex max-w-[64ch] gap-3 text-[1.02rem] leading-relaxed text-white">
            <Icon className={cn('mt-1 size-5 shrink-0', look.mark)} aria-hidden="true" />
            <span>
              {t(`loanpage.cover.${verdict}`, {
                profit: compact(expected.profit_before_loan, lang),
                cover: number(expected.payment_cover ?? 0, 1),
              })}
              {badMonthFails && (
                <span className="mt-1 block text-[0.9rem] text-white/55">
                  {t('risk.bad_scenario_cannot_cover_loan', {
                    profit: compact(bad.profit_before_loan, lang),
                    payment: compact(bad.loan_payment, lang),
                  })}
                </span>
              )}
            </span>
          </p>
          <Why tone="dark">{t('loan.dscr_note')}</Why>
        </div>

        {expected.profit_before_loan > 0 && (
          <figure className="mt-6">
            <figcaption className="sr-only">{t('loanpage.split.label')}</figcaption>
            <div className="flex h-3 gap-[3px] overflow-hidden rounded-full bg-white/10">
              <div
                className="h-full rounded-l-full bg-[#ff8fb4] transition-[width] duration-700 ease-[cubic-bezier(.2,.8,.2,1)]"
                style={{ width: `${share * 100}%` }}
              />
              {share < 1 && <div className="h-full flex-1 rounded-r-full bg-brand-bright" />}
            </div>
            <div className="mt-3 flex flex-wrap justify-between gap-x-6 gap-y-1 text-[0.86rem]">
              <span className="flex items-center gap-2 text-white/65">
                <span className="size-2.5 rounded-[3px] bg-[#ff8fb4]" aria-hidden="true" />
                {t('loanpage.split.payment')}
                <span className="num font-medium text-white">
                  {compact(expected.loan_payment, lang)} · {percent(share)}
                </span>
              </span>
              {expected.profit_after_loan > 0 && (
                <span className="flex items-center gap-2 text-white/65">
                  <span className="size-2.5 rounded-[3px] bg-brand-bright" aria-hidden="true" />
                  {t('loanpage.split.left')}
                  <span className="num font-medium text-white">{compact(expected.profit_after_loan, lang)}</span>
                </span>
              )}
            </div>
          </figure>
        )}
      </div>
    </section>
  )
}

export function LoanSection({ view, number: n }: { view: BusinessView; number: number }) {
  const { t } = useTranslation()
  const remove = usePatchInputs(view.business.id)
  const schedule = view.results.model.loan_schedule
  const loans = view.results.loans
  const needed = view.results.needed
  const checked = shortDate((loans as { rules_version?: string } | null)?.rules_version ?? view.inputs.assumptions.on_date)

  return (
    <>
      <SectionHead
        number={n}
        icon={<ICONS.Banknote />}
        kicker={t('report.nav.loan')}
        title={t('loanpage.title')}
        lead={t('loanpage.lead')}
        actions={
          schedule ? (
            <button
              type="button"
              onClick={() => remove.mutate({ assumptions: { loan: null } })}
              disabled={remove.isPending}
              className="inline-flex items-center gap-2 rounded-full border border-line bg-white px-4 py-2.5 text-[0.86rem] font-medium text-quiet transition-colors hover:border-loss/50 hover:text-loss disabled:opacity-60"
            >
              {remove.isPending && <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />}
              {remove.isPending ? t('loanpage.removing') : t('loanpage.remove')}
            </button>
          ) : undefined
        }
      />

      {!schedule ? (
        needed && loans?.for_gap ? (
          // No loan, but the start is not covered: the gap and the banks that lend it.
          <GapLoan view={view} needed={needed} checked={checked} />
        ) : (
          <>
            {needed?.enough && (
              <div className="mb-6">
                <EnoughMoney needed={needed} />
              </div>
            )}
            <EmptyLoan view={view} />
          </>
        )
      ) : (
        <>
          <LoanLead schedule={schedule} expected={scenario(view, 'expected')} bad={scenario(view, 'bad')} />
          <div className="mt-6 grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,21rem)_minmax(0,1fr)]">
            <LoanControls view={view} schedule={schedule} />
            <DebtCharts schedule={schedule} />
          </div>
          <div className="mt-6">
            <Funding view={view} />
          </div>
          {loans && loans.results.length > 0 && (
            <div className="mt-6">
              <ProductList products={loans.results} yours={schedule.annual_rate} checked={checked} />
            </div>
          )}
        </>
      )}
    </>
  )
}
