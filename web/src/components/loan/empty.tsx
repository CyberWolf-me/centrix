import { LoaderCircle, Plus } from 'lucide-react'
import { useId, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { cta, Notice } from '@/components/app/parts'
import { Centrix, CentrixSays } from '@/components/brand/centrix'
import type { BusinessView } from '@/lib/api'
import { usePatchInputs } from '@/lib/business'
import { money, number, parseNumber } from '@/lib/format'
import { useLang } from '@/lib/i18n'

/** No loan in the plan yet: Centrix says what the page would show, and the owner can add one here. */
export function EmptyLoan({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const id = useId()
  const patch = usePatchInputs(view.business.id)
  const gap = view.results.model.funding.gap
  const [amount, setAmount] = useState(gap > 0 ? Math.round(gap) : 50_000_000)
  const [draft, setDraft] = useState<string | null>(null)
  const text = draft ?? number(amount)

  const add = () =>
    patch.mutate({
      assumptions: {
        loan: { amount, annual_rate: 0.24, term_months: 36, grace_months: 0, method: 'annuity' },
      },
    })

  return (
    <section className="relative overflow-hidden rounded-[20px] border border-line bg-white">
      <div
        aria-hidden="true"
        className="dotgrid pointer-events-none absolute inset-y-0 right-0 hidden w-1/2 [mask-image:radial-gradient(80%_80%_at_100%_50%,#000_10%,transparent_70%)] md:block"
      />
      <div className="relative grid gap-8 p-7 sm:p-10 md:grid-cols-[minmax(0,1fr)_auto] md:items-center">
        <div className="max-w-[40rem]">
          <div className="flex items-start gap-3 sm:gap-4">
            <Centrix mood="idle" size={64} look="right" className="shrink-0" />
            <CentrixSays tail="left" className="min-w-0">
              <h2 className="text-[clamp(1.2rem,2vw,1.5rem)] font-semibold leading-snug text-ink">
                {t('loanpage.empty.title')}
              </h2>
              <p className="mt-1.5 text-[0.98rem] leading-relaxed text-quiet">{t('loanpage.empty.text')}</p>
            </CentrixSays>
          </div>

          {gap > 0 && (
            <Notice level="warning" className="mt-6">
              {t('risk.funding_gap', { gap: money(gap, lang) })}
            </Notice>
          )}

          <form
            className="mt-7 flex flex-wrap items-end gap-3"
            onSubmit={(event) => {
              event.preventDefault()
              add()
            }}
          >
            <div className="min-w-0 flex-1 basis-60">
              <label htmlFor={id} className="text-[0.92rem] text-quiet">
                {t('loan.amount')}
              </label>
              <div className="mt-2 flex h-12 items-center gap-2 rounded-2xl border border-line bg-frost px-4 transition-colors focus-within:border-brand focus-within:bg-white focus-within:ring-4 focus-within:ring-brand/15">
                <input
                  id={id}
                  inputMode="numeric"
                  autoComplete="off"
                  value={text}
                  onFocus={(event) => event.currentTarget.select()}
                  onChange={(event) => {
                    const digits = event.target.value.replace(/[^\d]/g, '').slice(0, 12)
                    setDraft(digits === '' ? '' : number(Number(digits)))
                    const parsed = parseNumber(digits)
                    if (parsed !== null && parsed > 0) setAmount(parsed)
                  }}
                  onBlur={() => setDraft(null)}
                  className="num w-full min-w-0 bg-transparent text-[1.15rem] font-semibold text-ink outline-none"
                />
                <span className="shrink-0 text-[0.9rem] text-quiet">{t('loanpage.amountUnit')}</span>
              </div>
            </div>
            <button type="submit" disabled={patch.isPending || amount <= 0} className={cta}>
              {patch.isPending ? (
                <LoaderCircle className="size-4.5 animate-spin" aria-hidden="true" />
              ) : (
                <Plus className="size-4.5" aria-hidden="true" />
              )}
              {patch.isPending ? t('loanpage.empty.adding') : t('loanpage.empty.add')}
            </button>
          </form>
          <p className="mt-3 text-[0.85rem] text-quiet">{t('loanpage.empty.defaults')}</p>
          {patch.isError && (
            <p role="alert" className="mt-3 text-[0.9rem] text-loss">
              {t('loanpage.failed')}
            </p>
          )}
        </div>
      </div>
    </section>
  )
}
