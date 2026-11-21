// Pieces of the intake conversation: the progress, one turn of the chat, and the brief card
// that fills in beside it.

import { Banknote, Check, ClipboardList, Info, MapPin, Mic, Pencil, ShoppingCart, Store } from 'lucide-react'
import { motion } from 'motion/react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Centrix, CentrixSays, type CentrixMood } from '@/components/brand/centrix'
import { AnchorBadge } from '@/components/map'
import type { SuggestedSpot } from '@/lib/api'
import { number, tidy } from '@/lib/format'
import { compactParts } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'

export const STEPS = ['type', 'place', 'money', 'sales', 'go'] as const
export type Step = (typeof STEPS)[number]
const EASE = [0.22, 1, 0.36, 1] as const

export function Progress({ step }: { step: number }) {
  const { t } = useTranslation()
  const total = STEPS.length - 1
  return (
    <div className="flex items-center gap-3">
      <ol className="flex items-center gap-1.5" aria-hidden="true">
        {STEPS.slice(0, total).map((key, index) => (
          <li
            key={key}
            className={cn(
              'h-2 rounded-full transition-all duration-500',
              index < step ? 'w-2 bg-brand' : index === step ? 'w-7 bg-violet' : 'w-2 bg-ink/15',
            )}
          />
        ))}
      </ol>
      <p className="hidden text-[0.85rem] text-quiet sm:block">
        {step < total ? t('intake.progress', { n: step + 1, total }) : t('intake.step.go')}
      </p>
    </div>
  )
}

/** One turn: Centrix's question (live when current), the rich input, and the owner's answer. */
export function Turn({
  question,
  hint,
  mood,
  current,
  answer,
  onEdit,
  children,
}: {
  question: string
  hint?: string
  mood: CentrixMood
  current: boolean
  answer?: string
  onEdit?: () => void
  children?: ReactNode
}) {
  const { t } = useTranslation()
  return (
    <motion.li
      layout="position"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: EASE }}
      className="list-none"
    >
      <div className="flex items-end gap-2 sm:gap-3">
        <Centrix mood={current ? mood : 'idle'} size={current ? 64 : 44} className={cn('-mb-1 shrink-0 transition-[width,height]', !current && 'opacity-80')} />
        <CentrixSays tail="left" className={cn('max-w-[36rem] min-w-0', current ? 'text-[1.02rem]' : 'text-[0.92rem] text-ink/80')}>
          {current ? <span aria-live="polite">{question}</span> : question}
          {hint && current && <span className="mt-1 block text-[0.88rem] text-quiet">{hint}</span>}
        </CentrixSays>
      </div>
      {current && children && <div className="mt-4 sm:pl-[4.75rem]">{children}</div>}
      {!current && answer && (
        <div className="mt-2 flex justify-end">
          <button
            type="button"
            onClick={onEdit}
            className="group inline-flex max-w-full items-center gap-2 rounded-[1.1rem] rounded-br-md bg-ink px-4 py-2.5 text-left text-[0.95rem] font-medium text-white shadow-card transition-colors hover:bg-ink-soft"
          >
            <span className="min-w-0">{answer}</span>
            <Pencil className="size-3.5 shrink-0 opacity-50 transition-opacity group-hover:opacity-100" aria-hidden="true" />
            <span className="sr-only">{t('intake.edit')}</span>
          </button>
        </div>
      )}
    </motion.li>
  )
}

/** What the owner told Centrix by voice, in their words, and Centrix's confirmation. */
export function VoiceExchange({ transcript, say }: { transcript: string; say: string }) {
  const { t } = useTranslation()
  return (
    <motion.li
      layout="position"
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: EASE }}
      className="list-none space-y-3"
    >
      <div className="flex justify-end">
        <p className="max-w-[min(36rem,92%)] rounded-[1.1rem] rounded-br-md bg-ink px-4 py-2.5 text-[0.95rem] leading-relaxed text-white shadow-card">
          <span className="mb-1 flex items-center gap-1.5 text-[0.75rem] font-semibold text-white/60">
            <Mic className="size-3.5" aria-hidden="true" />
            {t('start.voice.you')}
          </span>
          «{transcript}»
        </p>
      </div>
      <div className="flex items-end gap-2 sm:gap-3">
        <Centrix mood="happy" size={44} className="-mb-1 shrink-0" />
        <CentrixSays tail="left" className="max-w-[36rem] min-w-0 text-[0.95rem]">
          {say}
        </CentrixSays>
      </div>
    </motion.li>
  )
}

function Row({ icon, label, value, done }: { icon: ReactNode; label: string; value?: string; done: boolean }) {
  const { t } = useTranslation()
  return (
    <div className="flex items-start gap-3 py-2.5">
      <span
        className={cn(
          'grid size-8 shrink-0 place-items-center rounded-xl transition-colors duration-300',
          done ? 'bg-brand-wash text-brand-ink' : 'bg-cloud text-quiet',
        )}
      >
        {icon}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[0.75rem] font-medium text-quiet">{label}</p>
        <motion.p
          key={value ?? ''}
          initial={{ opacity: 0, x: -4 }}
          animate={{ opacity: 1, x: 0 }}
          className={cn('truncate text-[0.95rem]', value ? 'font-semibold text-ink' : 'text-quiet/70')}
        >
          {value || t('intake.brief.empty')}
        </motion.p>
      </div>
      {done && <Check className="mt-2 size-4 shrink-0 text-brand" aria-hidden="true" />}
    </div>
  )
}

export interface BriefFigures {
  profit: number
  tax: number
  payment: number
  hasLoan: boolean
}

/** The brief: a window that fills in as the owner answers, with a first estimate at the end. */
export function Brief({
  values,
  step,
  figures,
  waiting,
  pending,
  action,
  className,
}: {
  values: Record<'type' | 'place' | 'money' | 'sales', string | undefined>
  step: number
  figures: BriefFigures | null
  waiting: boolean
  /** Why there are no figures yet (some are left to Centrix's research). */
  pending?: string
  action?: ReactNode
  className?: string
}) {
  const { t } = useTranslation()
  const lang = useLang()
  const ready = step >= STEPS.length - 1
  const profit = figures ? compactParts(Math.abs(figures.profit), lang) : null
  const tax = figures ? compactParts(figures.tax, lang) : null
  const payment = figures && figures.payment > 0 ? compactParts(figures.payment, lang) : null
  return (
    <section
      aria-label={t('intake.brief')}
      className={cn('overflow-hidden rounded-[1.1rem] border border-line bg-white shadow-window', className)}
    >
      <div className="flex h-10 items-center gap-2 border-b border-line bg-cloud px-4 text-[0.82rem] font-semibold text-ink">
        <ClipboardList className="size-4 text-quiet" aria-hidden="true" />
        <span className="flex-1">{t('intake.brief')}</span>
        <span
          className={cn(
            'inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[0.72rem] font-semibold',
            ready ? 'bg-profit-wash text-profit' : 'bg-violet-wash text-violet-ink',
          )}
        >
          <span className={cn('size-1.5 rounded-full', ready ? 'bg-profit' : 'animate-pulse bg-violet')} />
          {ready ? t('intake.brief.ready') : t('intake.brief.draft')}
        </span>
      </div>
      <div className="divide-y divide-line/70 px-4">
        <Row icon={<Store className="size-4" />} label={t('intake.step.type')} value={values.type} done={step > 0} />
        <Row icon={<MapPin className="size-4" />} label={t('intake.step.place')} value={values.place} done={step > 1} />
        <Row icon={<Banknote className="size-4" />} label={t('intake.step.money')} value={values.money} done={step > 2} />
        <Row icon={<ShoppingCart className="size-4" />} label={t('intake.step.sales')} value={values.sales} done={step > 3} />
      </div>
      {step >= 2 && (
        <div className="m-3 rounded-[0.9rem] bg-ink p-4 text-white">
          {figures && profit ? (
            <>
              <p className="text-[0.78rem] text-white/60">{figures.profit >= 0 ? t('intake.brief.profit') : t('intake.brief.loss')}</p>
              <p className={cn('figure mt-1 text-[1.9rem] leading-none font-semibold', figures.profit >= 0 ? 'text-[#a9c8ff]' : 'text-[#ff8f93]')}>
                {figures.profit < 0 && '−'}
                {profit.text}
                <span className="ml-1.5 text-[0.85rem] font-medium tracking-normal text-white/60">{profit.unit}</span>
              </p>
              {figures.hasLoan && <p className="mt-1 text-[0.75rem] text-white/50">{t('intake.brief.afterLoan')}</p>}
              <dl className="mt-3 grid grid-cols-2 gap-3 border-t border-white/10 pt-3 text-[0.8rem]">
                <div>
                  <dt className="text-white/55">{t('intake.brief.tax')}</dt>
                  <dd className="num font-semibold">{tax ? `${tax.text} ${tax.unit}` : '—'}</dd>
                </div>
                <div>
                  <dt className="text-white/55">{t('intake.brief.payment')}</dt>
                  <dd className="num font-semibold">{payment ? `${payment.text} ${payment.unit}` : t('intake.brief.noLoan')}</dd>
                </div>
              </dl>
              <p className="mt-3 text-[0.72rem] text-white/45">{t('intake.brief.estimate')}</p>
            </>
          ) : (
            <p className={cn('text-[0.85rem] text-white/60', !pending && 'mono')}>{pending ?? (waiting ? t('intake.say.waiting') : '—')}</p>
          )}
        </div>
      )}
      {action && <div className="border-t border-line p-3 max-lg:hidden">{action}</div>}
    </section>
  )
}

/**
 * Centrix's suggested spots as compact cards, numbered like the violet pins on the map: people
 * and same-type competitors within 500 m, and the nearest metro or bazaar. Facts only; `rule`
 * says how they were ordered. Without `actionLabel` the whole card is the button.
 */
export function SpotCards({
  spots,
  rule,
  onPick,
  onHover,
  actionLabel,
  busy,
  className,
}: {
  spots: SuggestedSpot[]
  rule?: string
  onPick: (index: number) => void
  onHover?: (index: number | null) => void
  actionLabel?: string
  busy?: number | null
  className?: string
}) {
  const { t } = useTranslation()
  const lang = useLang()
  const fix = (text: string) => (lang === 'uz' ? tidy(text) : text)
  return (
    <div className={className}>
      <p className="mb-2 text-[0.8rem] leading-snug text-quiet">{t('spots.within', { radius: number(spots[0]?.radius_m ?? 500) })}</p>
      <ol className="grid gap-2 sm:grid-cols-3" aria-label={t('spots.label')}>
        {spots.map((spot, index) => {
          const body = (
            <>
              <span className="flex items-center justify-between gap-2">
                <span className="grid size-7 shrink-0 place-items-center rounded-full bg-violet text-[0.85rem] font-bold text-white shadow-card ring-2 ring-white">
                  <span aria-hidden="true">{index + 1}</span>
                  <span className="sr-only">{t('spots.n', { n: index + 1 })}</span>
                </span>
                {spot.nearest && (
                  // The nearest metro or bazaar in short ("metro 420 m"); its name on hover.
                  <span
                    className="inline-flex min-w-0 items-center gap-1.5 rounded-full bg-frost py-1 pr-2.5 pl-1.5 text-[0.78rem] text-ink"
                    title={fix(spot.nearest.name ?? spot.nearest.kind_name)}
                  >
                    <AnchorBadge letter={spot.nearest.letter} size={15} />
                    <span className="truncate">
                      {t(spot.nearest.kind === 'metro' ? 'spots.hub.metro' : 'spots.hub.bazaar')}{' '}
                      <span className="num text-quiet">{t('spots.metres', { n: number(spot.nearest.distance_m) })}</span>
                    </span>
                    {spot.nearest.name && <span className="sr-only">({fix(spot.nearest.name)})</span>}
                  </span>
                )}
              </span>
              {/* Across the whole city, each spot is in a different district: name it. */}
              {spot.district?.name && <span className="mt-2 block truncate text-[0.9rem] font-semibold text-ink">{fix(spot.district.name)}</span>}
              {/* Three figures in a row on a phone (one card per row); in three narrow cards side
                  by side, residents and competitors share a row and the third gets its own line. */}
              <span className="mt-2.5 grid grid-cols-3 gap-2 sm:grid-cols-2 sm:gap-y-1.5">
                {[
                  { value: `≈ ${number(spot.residents)}`, label: t('spots.people'), wide: false },
                  { value: number(spot.competitors), label: t('spots.rivals'), wide: false },
                  { value: number(spot.anchor_count), label: t('spots.draw'), wide: true },
                ].map((figure) => (
                  <span key={figure.label} className={cn('min-w-0', figure.wide && 'sm:col-span-2 sm:flex sm:items-baseline sm:gap-1.5')}>
                    <span className="num block text-[1rem] leading-tight font-semibold whitespace-nowrap text-ink">{figure.value}</span>
                    <span className="block text-[0.72rem] leading-snug text-quiet">{figure.label}</span>
                  </span>
                ))}
              </span>
            </>
          )
          const frame =
            'flex h-full w-full flex-col rounded-[1rem] border-2 border-line bg-white p-3 text-left transition-[border-color,background-color,transform] duration-200'
          return (
            <li key={`${spot.lat},${spot.lon}`} onMouseEnter={() => onHover?.(index)} onMouseLeave={() => onHover?.(null)}>
              {actionLabel ? (
                <div className={frame}>
                  {body}
                  <button
                    type="button"
                    disabled={busy !== null && busy !== undefined}
                    onClick={() => onPick(index)}
                    className="mt-3 inline-flex h-9 items-center justify-center gap-1.5 self-start rounded-full bg-ink px-4 text-[0.85rem] font-semibold text-white transition-[background-color,opacity] hover:bg-ink-soft disabled:opacity-50"
                  >
                    <MapPin className="size-3.5" aria-hidden="true" />
                    {busy === index ? t('spots.saving') : actionLabel}
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => onPick(index)}
                  onFocus={() => onHover?.(index)}
                  onBlur={() => onHover?.(null)}
                  className={cn(frame, 'hover:-translate-y-0.5 hover:border-violet/60 hover:bg-violet-wash/40')}
                >
                  {body}
                </button>
              )}
            </li>
          )
        })}
      </ol>
      {rule && (
        <p className="mt-2.5 flex gap-2 text-[0.78rem] leading-relaxed text-quiet">
          <Info className="mt-0.5 size-3.5 shrink-0 text-violet-ink" aria-hidden="true" />
          <span>{rule}</span>
        </p>
      )}
    </div>
  )
}
