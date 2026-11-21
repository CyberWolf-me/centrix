import { Check, CircleAlert, LoaderCircle } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Panel } from '@/components/app/parts'
import { rate } from '@/components/taxes/dates'
import { Segmented } from '@/components/taxes/segmented'
import type { BusinessView, LoanSchedule } from '@/lib/api'
import { usePatchInputs } from '@/lib/business'
import { number, parseNumber } from '@/lib/format'
import { LabeledSlider } from './slider'

type Method = LoanSchedule['method']

interface Draft {
  amount: number
  rate: number
  term: number
  method: Method
}

const fromSchedule = (s: LoanSchedule): Draft => ({
  amount: s.amount,
  rate: s.annual_rate,
  term: s.term_months,
  method: s.method,
})

const MAX_AMOUNT = 100_000_000_000

/** A money box that keeps its thousands spaces while typing. */
function AmountInput({ value, onChange, label }: { value: number; onChange: (v: number) => void; label: string }) {
  const { t } = useTranslation()
  const id = useId()
  const [draft, setDraft] = useState<string | null>(null)
  const text = draft ?? number(value)
  return (
    <div>
      <label htmlFor={id} className="text-[0.92rem] text-quiet">
        {label}
      </label>
      <div className="mt-2 flex items-baseline gap-2 rounded-2xl border border-line bg-frost px-4 py-3 transition-colors focus-within:border-brand focus-within:bg-white focus-within:ring-4 focus-within:ring-brand/15 hover:border-ink/25">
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
            if (parsed !== null && parsed > 0) onChange(Math.min(MAX_AMOUNT, parsed))
          }}
          onBlur={() => setDraft(null)}
          className="num w-full min-w-0 bg-transparent text-[1.15rem] font-semibold text-ink outline-none"
        />
        <span className="shrink-0 text-[0.9rem] text-quiet">{t('loanpage.amountUnit')}</span>
      </div>
    </div>
  )
}

/** Try other terms. Every change is sent, after a short pause, and the whole plan recalculates. */
export function LoanControls({ view, schedule }: { view: BusinessView; schedule: LoanSchedule }) {
  const { t } = useTranslation()
  const patch = usePatchInputs(view.business.id)
  const [draft, setDraft] = useState<Draft>(() => fromSchedule(schedule))
  const [saved, setSaved] = useState(false)
  // Counts the owner's edits, so a reply to an older edit never overwrites a newer one.
  const edits = useRef(0)
  const sent = useRef(0)

  // When the numbers change from elsewhere (the adviser, another tab), follow them.
  useEffect(() => {
    if (edits.current === sent.current && !patch.isPending) setDraft(fromSchedule(schedule))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [schedule.amount, schedule.annual_rate, schedule.term_months, schedule.method])

  useEffect(() => {
    if (edits.current === sent.current) return
    const timer = setTimeout(() => {
      const version = edits.current
      sent.current = version
      patch.mutate(
        {
          assumptions: {
            loan: {
              amount: Math.round(draft.amount),
              annual_rate: Math.round(draft.rate * 10_000) / 10_000,
              term_months: draft.term,
              method: draft.method,
            },
          },
        },
        { onSuccess: () => setSaved(version === edits.current) },
      )
    }, 450)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft])

  const update = (part: Partial<Draft>) => {
    edits.current += 1
    setSaved(false)
    setDraft((d) => ({ ...d, ...part }))
  }

  const busy = patch.isPending || edits.current !== sent.current

  return (
    <Panel title={t('loanpage.try.title')} hint={t('loanpage.try.hint')} className="min-w-0 lg:sticky lg:top-8">
      <div className="space-y-7">
        <AmountInput label={t('loan.amount')} value={draft.amount} onChange={(amount) => update({ amount })} />

        <LabeledSlider
          label={t('loan.term')}
          value={draft.term}
          valueText={t('loanpage.months', { n: draft.term })}
          onChange={(term) => update({ term })}
          min={3}
          max={120}
          step={3}
          hint={
            <>
              <span>{t('loanpage.months', { n: 3 })}</span>
              <span>{t('loanpage.months', { n: 120 })}</span>
            </>
          }
        />

        <LabeledSlider
          label={t('loan.rate')}
          value={Math.round(draft.rate * 1000) / 10}
          valueText={rate(draft.rate)}
          onChange={(value) => update({ rate: value / 100 })}
          min={0}
          max={60}
          step={0.5}
          hint={
            <>
              <span>0%</span>
              <span>60%</span>
            </>
          }
        />

        <div>
          <p className="text-[0.92rem] text-quiet">{t('loan.method')}</p>
          <Segmented<Method>
            className="mt-2 w-full"
            label={t('loan.method')}
            value={draft.method}
            onChange={(method) => update({ method })}
            options={(['annuity', 'differentiated'] as const).map((m) => ({
              value: m,
              label: t(`loanpage.method.${m}`),
            }))}
          />
          <p className="mt-2 text-[0.85rem] text-quiet">{t(`loanpage.method.${draft.method}.hint`)}</p>
        </div>

        <p aria-live="polite" className="flex h-5 items-center gap-2 text-[0.85rem]">
          {busy ? (
            <>
              <LoaderCircle className="size-4 animate-spin text-brand" aria-hidden="true" />
              <span className="text-quiet">{t('loanpage.saving')}</span>
            </>
          ) : patch.isError ? (
            <>
              <CircleAlert className="size-4 text-loss" aria-hidden="true" />
              <span className="text-ink">{t('loanpage.failed')}</span>
            </>
          ) : saved ? (
            <>
              <Check className="size-4 text-brand" aria-hidden="true" />
              <span className="text-quiet">{t('loanpage.saved')}</span>
            </>
          ) : null}
        </p>
      </div>

    </Panel>
  )
}
