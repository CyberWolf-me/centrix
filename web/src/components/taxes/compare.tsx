import { Ban, Check, ClipboardCheck, Info, LoaderCircle, TrendingDown } from 'lucide-react'
import { useRef, type KeyboardEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Figure } from '@/components/app/figure'
import type { Coded, Lang, LegalForm, Regime } from '@/lib/api'
import { compact, percent } from '@/lib/format'
import { cn } from '@/lib/utils'
import { codedText } from './dates'

function Tag({ kind }: { kind: 'cheapest' | 'plan' | 'unavailable' }) {
  const { t } = useTranslation()
  const look = {
    cheapest: { icon: TrendingDown, box: 'bg-profit-wash text-ink', mark: 'text-profit' },
    plan: { icon: ClipboardCheck, box: 'bg-brand-wash text-ink', mark: 'text-brand' },
    unavailable: { icon: Ban, box: 'bg-ink/[0.05] text-quiet', mark: 'text-quiet' },
  }[kind]
  const Icon = look.icon
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[0.8rem] font-medium whitespace-nowrap',
        look.box,
      )}
    >
      <Icon className={cn('size-3.5', look.mark)} aria-hidden="true" />
      {t(`taxes.tag.${kind}`)}
    </span>
  )
}

/** The three regimes as bars of yearly tax. Choosing a row shows what its total is made of. */
export function RegimeBars({
  regimes,
  scale,
  selected,
  onSelect,
  cheapest,
  planned,
  lang,
  year,
}: {
  regimes: Regime[]
  /** The largest total across both legal forms, so switching form shows the real difference. */
  scale: number
  selected: string
  onSelect: (code: string) => void
  cheapest: string | null
  planned: string | null
  lang: Lang
  year: number
}) {
  const { t } = useTranslation()
  const refs = useRef<(HTMLButtonElement | null)[]>([])
  const index = Math.max(
    0,
    regimes.findIndex((r) => r.regime === selected),
  )
  const cheapestTotal = regimes.find((r) => r.regime === cheapest)?.total ?? null

  const onKey = (event: KeyboardEvent<HTMLButtonElement>) => {
    const step = event.key === 'ArrowDown' || event.key === 'ArrowRight' ? 1 : event.key === 'ArrowUp' || event.key === 'ArrowLeft' ? -1 : 0
    if (!step) return
    event.preventDefault()
    const next = (index + step + regimes.length) % regimes.length
    onSelect(regimes[next].regime)
    refs.current[next]?.focus()
  }

  return (
    <div role="radiogroup" aria-label={t('taxes.compare.list')} className="space-y-2.5">
      {regimes.map((regime, i) => {
        const chosen = regime.regime === selected
        const width = scale > 0 ? Math.max(0.015, regime.total / scale) : 0
        const extra =
          regime.available && cheapestTotal !== null && regime.regime !== cheapest ? regime.total - cheapestTotal : 0
        return (
          <button
            key={regime.regime}
            ref={(node) => {
              refs.current[i] = node
            }}
            type="button"
            role="radio"
            aria-checked={chosen}
            tabIndex={chosen ? 0 : -1}
            onClick={() => onSelect(regime.regime)}
            onKeyDown={onKey}
            className={cn(
              'group block w-full rounded-2xl border px-4 py-4 text-left transition-[background-color,border-color,box-shadow] sm:px-5',
              chosen ? 'border-brand/40 bg-white shadow-card ring-2 ring-brand/15' : 'border-line hover:border-ink/20 hover:bg-frost/60',
            )}
          >
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
              <span className={cn('text-[1rem] font-medium', regime.available ? 'text-ink' : 'text-quiet')}>
                {t(`regime.${regime.regime}`)}
              </span>
              {regime.regime === cheapest && <Tag kind="cheapest" />}
              {regime.regime === planned && <Tag kind="plan" />}
              {!regime.available && <Tag kind="unavailable" />}
            </span>

            <span className="mt-3 flex items-center gap-4">
              <span className="relative block h-3 flex-1 overflow-hidden rounded-full bg-frost">
                <span
                  className={cn(
                    'absolute inset-y-0 left-0 rounded-full transition-[width,background-color] duration-700 ease-[cubic-bezier(.2,.8,.2,1)]',
                    !regime.available ? 'bg-ink/20' : chosen ? 'bg-brand' : 'bg-brand/40 group-hover:bg-brand/60',
                  )}
                  style={{ width: `${width * 100}%` }}
                />
              </span>
              <Figure
                value={regime.total}
                lang={lang}
                className={cn(
                  'w-[7.5rem] shrink-0 text-right text-[1.05rem] font-semibold',
                  regime.available ? 'text-ink' : 'text-quiet',
                )}
                unitClassName="text-[0.68em]"
              />
            </span>

            {!regime.available ? (
              <span className="mt-2 block text-[0.88rem] leading-snug text-quiet">
                {regime.unavailable_reasons
                  .map((reason) => codedText(`taxes.reason.${reason.code}`, reason.params, t, lang, year))
                  .join(' ')}
              </span>
            ) : extra > 0 ? (
              <span className="mt-2 block text-[0.85rem] text-quiet">
                {t('taxes.more', { amount: compact(extra, lang) })}
              </span>
            ) : null}
          </button>
        )
      })}
    </div>
  )
}

/** What one regime's yearly total is made of, and the button that puts it in the plan. */
export function RegimeDetail({
  form,
  regime,
  planned,
  pending,
  onApply,
  lang,
  year,
}: {
  form: LegalForm
  regime: Regime
  planned: boolean
  pending: boolean
  onApply: () => void
  lang: Lang
  year: number
}) {
  const { t } = useTranslation()
  const notes: Coded[] = regime.notes
  return (
    <div className="flex h-full flex-col">
      <p className="text-sm text-quiet">{t('taxes.detail.title')}</p>
      <h3 className="mt-1 text-[1.2rem] font-semibold leading-snug text-ink">
        {t(`taxes.form.${form}`)} · {t(`regime.${regime.regime}`)}
      </h3>

      <dl className="mt-5">
        {regime.lines.map((line) => (
          <div key={line.code} className="flex items-baseline justify-between gap-6 border-b border-ink/10 py-3">
            <dt className="text-[0.95rem] text-quiet">{t(`taxline.${line.code}`)}</dt>
            <dd className="flex shrink-0 items-baseline gap-3">
              <span className="num hidden text-[0.8rem] text-quiet sm:inline">
                {regime.total > 0 ? percent(line.amount / regime.total) : ''}
              </span>
              <Figure value={line.amount} lang={lang} form="full" className="text-[0.98rem] text-ink" />
            </dd>
          </div>
        ))}
        <div className="flex items-baseline justify-between gap-6 pt-4">
          <dt className="text-[0.95rem] font-medium text-ink">{t('taxes.detail.total')}</dt>
          <dd>
            <Figure value={regime.total} lang={lang} form="full" className="text-[1.15rem] font-semibold text-ink" />
          </dd>
        </div>
      </dl>

      {notes.length > 0 && (
        <ul className="mt-5 space-y-2">
          {notes.map((note) => (
            <li key={note.code} className="flex gap-2.5 text-[0.88rem] leading-snug text-quiet">
              <Info className="mt-0.5 size-4 shrink-0 text-quiet/70" aria-hidden="true" />
              {codedText(`taxes.note.${note.code}`, note.params, t, lang, year)}
            </li>
          ))}
        </ul>
      )}

      <div className="mt-auto pt-7">
        {planned ? (
          <p className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-3 text-[0.95rem] font-medium text-ink shadow-card">
            <Check className="size-4.5 text-brand" aria-hidden="true" />
            {t('taxes.apply.current')}
          </p>
        ) : !regime.available ? (
          <p className="inline-flex items-center gap-2 rounded-full bg-white px-4 py-3 text-[0.95rem] text-quiet">
            <Ban className="size-4.5" aria-hidden="true" />
            {t('taxes.apply.unavailable')}
          </p>
        ) : (
          <>
            <button
              type="button"
              onClick={onApply}
              disabled={pending}
              aria-busy={pending}
              className="inline-flex h-12 items-center gap-2.5 rounded-full bg-ink px-6 font-heading text-[0.9rem] font-semibold text-white transition-[background-color,transform] hover:-translate-y-0.5 hover:bg-ink-soft active:translate-y-0 disabled:pointer-events-none disabled:opacity-70"
            >
              {pending && <LoaderCircle className="size-4.5 animate-spin" aria-hidden="true" />}
              {pending ? t('taxes.apply.pending') : t('taxes.apply')}
            </button>
            <p className="mt-2.5 text-[0.85rem] text-quiet">{t('taxes.apply.hint')}</p>
          </>
        )}
      </div>
    </div>
  )
}

