// Budget Card, after Watermelon UI (MIT, registry.watermelon.sh/r/budget-card), reworked for
// "where a month's money goes": the month's revenue on top, how much of it the costs take,
// what is left, and the costs as one bar cut into its parts. Keeps the original's corner marks.

import { motion, useReducedMotion } from 'motion/react'
import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface BudgetPart {
  key: string
  label: string
  amount: number
  /** The amount as the reader sees it. */
  shown: string
  /** A background class for the swatch and the bar. */
  swatch: string
}

const corner = 'pointer-events-none absolute size-3 border-ink/70'

export function BudgetCard({
  eyebrow,
  control,
  total,
  usedLabel,
  usedTitle,
  used,
  usedShare,
  usedShareText,
  leftLabel,
  left,
  leftTone,
  breakdownLabel,
  parts,
  footer,
  className,
}: {
  eyebrow: string
  /** Beside the eyebrow: a switch, for example. */
  control?: ReactNode
  total: ReactNode
  usedLabel: string
  /** Above the bar; the label is used below it. */
  usedTitle?: string
  used: ReactNode
  /** 0 to 1 (or more when costs run past revenue). */
  usedShare: number
  usedShareText: string
  leftLabel: string
  left: ReactNode
  leftTone: 'gain' | 'loss'
  breakdownLabel: string
  parts: BudgetPart[]
  footer?: ReactNode
  className?: string
}) {
  const still = useReducedMotion()
  const ease = still ? { duration: 0 } : { type: 'spring' as const, stiffness: 120, damping: 22 }
  const sum = parts.reduce((total, part) => total + Math.max(0, part.amount), 0) || 1

  return (
    <div className={cn('relative', className)}>
      <span className={cn(corner, 'left-0 top-0 border-l-[1.5px] border-t-[1.5px]')} aria-hidden="true" />
      <span className={cn(corner, 'right-0 top-0 border-r-[1.5px] border-t-[1.5px]')} aria-hidden="true" />
      <span className={cn(corner, 'bottom-0 left-0 border-b-[1.5px] border-l-[1.5px]')} aria-hidden="true" />
      <span className={cn(corner, 'bottom-0 right-0 border-b-[1.5px] border-r-[1.5px]')} aria-hidden="true" />

      <div className="m-[5px] overflow-hidden rounded-[14px] border border-line bg-white">
        <div className="p-5 sm:p-7">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-[0.95rem] text-quiet">{eyebrow}</p>
            {control}
          </div>
          <div className="mt-2">{total}</div>

          <p className="mt-6 text-[0.9rem] text-quiet">{usedTitle ?? usedLabel}</p>
          <div className="mt-2.5 h-2 overflow-hidden rounded-full bg-frost" aria-hidden="true">
            <motion.div
              className={cn('h-full rounded-full', usedShare > 1 ? 'bg-loss' : 'bg-linear-to-r from-ink/45 to-ink')}
              initial={false}
              animate={{ width: `${Math.min(1, usedShare) * 100}%` }}
              transition={ease}
            />
          </div>
          <div className="mt-3 flex items-end justify-between gap-4">
            <div>
              <span className="block text-[0.8rem] text-quiet">{usedLabel}</span>
              <span className="mt-1 flex items-center gap-2">
                <span className="text-[1.15rem] font-medium text-ink">{used}</span>
                <span className="num rounded-md border border-line bg-frost px-1.5 py-px text-[0.75rem] text-quiet">
                  {usedShareText}
                </span>
              </span>
            </div>
            <div className="text-right">
              <span className="block text-[0.8rem] text-quiet">{leftLabel}</span>
              <span className={cn('mt-1 block text-[1.15rem] font-semibold', leftTone === 'gain' ? 'text-profit' : 'text-loss')}>
                {left}
              </span>
            </div>
          </div>
        </div>

        <div className="border-t border-line p-5 pt-6 sm:p-7">
          <p className="text-[0.9rem] text-quiet">{breakdownLabel}</p>
          <div className="mt-3 flex h-2 gap-1.5" aria-hidden="true">
            {parts.map((part, index) => (
              <motion.span
                key={part.key}
                initial={still ? false : { scaleX: 0 }}
                animate={{ scaleX: 1, flexGrow: Math.max(0.0001, part.amount / sum) }}
                transition={{ ...ease, delay: still ? 0 : 0.15 + index * 0.06 }}
                className={cn('h-full origin-left rounded-full', part.swatch)}
                style={{ flexBasis: 0 }}
              />
            ))}
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3.5 sm:grid-cols-3">
            {parts.map((part) => (
              <div key={part.key} className="min-w-0">
                <dt className="flex items-start gap-1.5 text-[0.8rem] leading-snug text-quiet">
                  <span className={cn('mt-[0.32rem] size-2 shrink-0 rounded-full', part.swatch)} aria-hidden="true" />
                  {part.label}
                </dt>
                <dd className="num mt-0.5 text-[1rem] text-ink">{part.shown}</dd>
              </div>
            ))}
          </dl>
          {footer && <div className="mt-6">{footer}</div>}
        </div>
      </div>
    </div>
  )
}
