// No loan in the plan, and the owner's own money does not cover the start: what is missing, the
// banks that lend it (as options, the profit stays without a loan), and one button to take it.
// Every figure is the calculators'.

import { LoaderCircle, Plus } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { cta } from '@/components/app/parts'
import { Centrix, CentrixSays } from '@/components/brand/centrix'
import { rate } from '@/components/taxes/dates'
import type { BusinessView, Needed } from '@/lib/api'
import { usePatchInputs } from '@/lib/business'
import { compact } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { Funding } from './funding'
import { ProductList } from './products'

/** The loan that would cover the gap, in the shape the inputs take. */
function gapLoan(needed: Needed, gap: number) {
  return { amount: gap, annual_rate: needed.annual_rate, term_months: needed.term_months, grace_months: 0, method: 'annuity' as const }
}

export function GapLoan({ view, needed, checked }: { view: BusinessView; needed: Needed; checked: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const patch = usePatchInputs(view.business.id)
  const loans = view.results.loans
  const gap = loans?.gap ?? needed.gap
  const loan = gapLoan(needed, gap)

  return (
    <>
      <section className="relative overflow-hidden rounded-[20px] border border-line bg-white">
        <div
          aria-hidden="true"
          className="dotgrid pointer-events-none absolute inset-y-0 right-0 hidden w-1/2 [mask-image:radial-gradient(80%_80%_at_100%_50%,#000_10%,transparent_70%)] md:block"
        />
        <div className="relative max-w-[44rem] p-7 sm:p-10">
          <div className="flex items-start gap-3 sm:gap-4">
            <Centrix mood="count" size={64} look="right" className="shrink-0" />
            <CentrixSays tail="left" className="min-w-0">
              <h2 className="num text-[clamp(1.2rem,2vw,1.5rem)] font-semibold leading-snug text-ink">
                {t('loanpage.gap.title', {
                  cost: compact(needed.startup_total, lang),
                  own: compact(needed.own_funds, lang),
                  gap: compact(gap, lang),
                })}
              </h2>
              <p className="mt-1.5 text-[0.98rem] leading-relaxed text-quiet">{t('loanpage.gap.text')}</p>
            </CentrixSays>
          </div>
          <div className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-3">
            <button
              type="button"
              onClick={() => patch.mutate({ assumptions: { loan } })}
              disabled={patch.isPending}
              className={cta}
            >
              {patch.isPending ? (
                <LoaderCircle className="size-4.5 animate-spin" aria-hidden="true" />
              ) : (
                <Plus className="size-4.5" aria-hidden="true" />
              )}
              {patch.isPending ? t('loanpage.empty.adding') : t('loanpage.gap.add')}
            </button>
            <p className="num text-[0.88rem] text-quiet">
              {t('loanpage.gap.terms', { amount: compact(gap, lang), rate: rate(loan.annual_rate), term: loan.term_months })}
            </p>
          </div>
          {patch.isError && (
            <p role="alert" className="mt-3 text-[0.9rem] text-loss">
              {t('loanpage.failed')}
            </p>
          )}
        </div>
      </section>

      <div className="mt-6">
        <Funding view={view} />
      </div>

      {loans && loans.results.length > 0 && (
        <div className="mt-6">
          <ProductList
            products={loans.results}
            yours={needed.annual_rate}
            checked={checked}
            title={t('loanpage.gap.products', { gap: compact(gap, lang) })}
            hint={t('loanpage.gap.hint', { term: needed.term_months })}
            yoursLabel={t('loanpage.gap.rate', { rate: rate(needed.annual_rate) })}
          />
        </div>
      )}
    </>
  )
}

/** Own money covers the start: a calm line; the owner can still add a loan below. */
export function EnoughMoney({ needed }: { needed: Needed }) {
  const { t } = useTranslation()
  const lang = useLang()
  return (
    <section className="flex items-start gap-3 rounded-[20px] border border-line bg-white p-6 sm:gap-4 sm:p-8">
      <Centrix mood="happy" size={56} look="right" className="shrink-0" />
      <CentrixSays tail="left" className="min-w-0">
        <h2 className="text-[clamp(1.1rem,1.8vw,1.35rem)] font-semibold leading-snug text-ink">{t('loanpage.enough.title')}</h2>
        <p className="num mt-1.5 text-[0.98rem] leading-relaxed text-quiet">
          {t('loanpage.enough.text', { cost: compact(needed.startup_total, lang), own: compact(needed.own_funds, lang) })}
        </p>
      </CentrixSays>
    </section>
  )
}
