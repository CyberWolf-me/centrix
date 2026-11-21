import { useTranslation } from 'react-i18next'
import { Row } from '@/components/app/parts'
import type { BusinessView } from '@/lib/api'
import { compact, percent } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'

/** Where the start-up money comes from, and the collateral a bank will want to see. */
export function Funding({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const f = view.results.model.funding
  const total = Math.max(f.startup_total, f.own_funds + f.loan_amount + f.gap, 1)
  const parts = [
    { key: 'own', label: t('startup.own'), value: f.own_funds, bar: 'bg-ink/25', dot: 'bg-ink/25' },
    { key: 'loan', label: t('startup.loan'), value: f.loan_amount, bar: 'bg-brand', dot: 'bg-brand' },
    { key: 'gap', label: t('startup.gap'), value: f.gap, bar: 'hatch-anor', dot: 'hatch-anor' },
  ].filter((p) => p.value > 0)

  return (
    <section className="rounded-[20px] border border-line bg-white p-6 sm:p-8">
      <div className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="text-[1.2rem] font-semibold text-ink">{t('loanpage.funding')}</h2>
        <p className="text-[0.9rem] text-quiet">
          {t('summary.startup')} <span className="num font-semibold text-ink">{compact(f.startup_total, lang)}</span>
        </p>
      </div>

      <div className="mt-5 flex h-4 gap-[3px] overflow-hidden rounded-full" aria-hidden="true">
        {parts.map((p, i) => (
          <div
            key={p.key}
            className={cn(
              'h-full transition-[width] duration-700 ease-[cubic-bezier(.2,.8,.2,1)]',
              p.bar,
              i === 0 && 'rounded-l-full',
              i === parts.length - 1 && 'rounded-r-full',
            )}
            style={{ width: `${(p.value / total) * 100}%` }}
          />
        ))}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-1.5 text-[0.88rem]">
        {parts.map((p) => (
          <li key={p.key} className="flex items-center gap-2 text-quiet">
            <span className={cn('size-2.5 rounded-[3px]', p.dot)} aria-hidden="true" />
            {p.label}
            <span className="num font-medium text-ink">
              {compact(p.value, lang)} · {percent(p.value / total)}
            </span>
          </li>
        ))}
      </ul>

      <dl className="mt-4 border-t border-line">
        <Row label={t('loanpage.collateral.yours')}>{compact(view.inputs.collateral_value, lang)}</Row>
        {view.results.loans && (
          <Row label={t('loan.typical_collateral')}>
            {compact(view.results.loans.typical_collateral_needed, lang)}
          </Row>
        )}
      </dl>
    </section>
  )
}
