// The statement window: the lines Centrix reads, arriving one by one, each gaining its category
// when it is sorted. A payment that repeats every month carries a small repeat mark; a line
// Centrix is not sure about asks its question right under it.

import { motion, useReducedMotion } from 'motion/react'
import { useEffect, useRef } from 'react'
import { useTranslation } from 'react-i18next'
import { Check, FileSpreadsheet, Repeat2 } from 'lucide-react'
import { MerchantLogo } from '@/components/brand/merchant'
import { number, percent } from '@/lib/format'
import { dayMonth } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import type { ReviewState, StatementRow } from './model'
import { Empty, Window } from './window'

function Row({
  row,
  fresh,
  category,
  answer,
  onAnswer,
}: {
  row: StatementRow
  fresh: boolean
  category: (id: string) => string
  answer: string | undefined
  onAnswer: (optionId: string) => void
}) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const question = row.question
  const chosen = question?.options.find((o) => o.id === answer)
  return (
    <motion.li
      data-row={row.id}
      data-anchor={fresh ? 'statement-row' : undefined}
      initial={still ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
      className={cn('border-b border-line/70 px-3 pt-2 pb-1.5 transition-colors duration-500', fresh && 'bg-violet-wash/60')}
    >
      <div className="grid grid-cols-[2.4rem_minmax(0,1fr)_auto] items-baseline gap-x-2">
        <span className="num text-[0.7rem] text-quiet">{dayMonth(row.date)}</span>
        <span className="flex min-w-0 items-center gap-1.5 self-center">
          <MerchantLogo name={row.counterparty} size={20} letter />
          <span translate="no" className="truncate text-[0.82rem] font-medium text-ink">{row.counterparty}</span>
          {row.recurring && (
            <motion.span
              initial={still ? false : { scale: 0.3, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              title={t('money.statement.repeats', { n: row.recurring.times })}
              className="grid size-4 shrink-0 place-items-center rounded-full bg-violet-wash text-violet-ink"
            >
              <Repeat2 className="size-2.5" strokeWidth={2.6} aria-hidden="true" />
              <span className="sr-only">{t('money.statement.repeats', { n: row.recurring.times })}</span>
            </motion.span>
          )}
        </span>
        <span className={cn('num text-[0.82rem] font-semibold whitespace-nowrap', row.direction === 'in' ? 'text-profit' : 'text-ink')}>
          {row.direction === 'in' ? '+' : '−'}
          {number(row.amount)}
        </span>
      </div>
      <div className="mt-0.5 flex h-[1.1rem] items-center pl-[2.9rem]">
        {row.category ? (
          <motion.span
            initial={still ? false : { opacity: 0, scale: 0.85, x: -4 }}
            animate={{ opacity: 1, scale: 1, x: 0 }}
            transition={{ duration: 0.25 }}
            className={cn(
              'inline-flex items-center rounded-full px-1.5 py-[2px] text-[0.66rem] leading-none ring-1',
              question && !chosen ? 'bg-gold-wash text-gold-ink ring-gold/40' : 'bg-cloud text-quiet ring-line',
            )}
          >
            {category(chosen ? chosen.id : row.category)}
          </motion.span>
        ) : (
          <span aria-hidden="true" className="h-2 w-12 rounded-full bg-frost" />
        )}
      </div>
      {question && (
        <div className="mt-2 ml-[2.9rem] rounded-xl bg-violet-wash px-3 py-2.5">
          <p className="text-[0.78rem] leading-snug text-ink">{question.text}</p>
          {chosen ? (
            <p className="mt-1.5 flex items-center gap-1.5 text-[0.74rem] font-medium text-violet-ink">
              <Check className="size-3.5" strokeWidth={3} aria-hidden="true" />
              {t('money.statement.answered')}: {chosen.label}
            </p>
          ) : (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {question.options.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => onAnswer(option.id)}
                  className="rounded-full bg-white px-2.5 py-1 text-[0.74rem] font-medium text-ink ring-1 ring-violet/30 hover:ring-violet"
                >
                  {option.label}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </motion.li>
  )
}

export function StatementWindow({
  state,
  active,
  category,
  unit,
  answers,
  onAnswer,
  className,
}: {
  state: ReviewState
  active: boolean
  /** A category's name from its id. */
  category: (id: string) => string
  /** The currency word for the column head. */
  unit: string
  /** Answers given on this screen, by question id. */
  answers: Record<string, string>
  onAnswer: (questionId: string | number, optionId: string) => void
  className?: string
}) {
  const { t } = useTranslation()
  const list = useRef<HTMLDivElement>(null)
  const { rows, freshRow, linesRead, linesTotal, sortedShare } = state
  const sorted = Math.round(sortedShare * 100)

  // The list follows the line Centrix is on.
  useEffect(() => {
    const box = list.current
    if (!box || freshRow === null) return
    const row = box.querySelector<HTMLElement>(`[data-row="${freshRow}"]`)
    if (!row) return
    const bottom = row.offsetTop + row.offsetHeight
    if (bottom > box.scrollTop + box.clientHeight - 24) box.scrollTo({ top: bottom - box.clientHeight + 56, behavior: 'smooth' })
    else if (row.offsetTop < box.scrollTop) box.scrollTo({ top: Math.max(0, row.offsetTop - 24), behavior: 'smooth' })
  }, [freshRow, rows.length])

  return (
    <Window
      id="statement"
      title={t('money.win.statement')}
      icon={<FileSpreadsheet className="size-4" aria-hidden="true" />}
      status={linesTotal ? <span className="num">{t('money.statement.lines', { n: number(linesRead), total: number(linesTotal) })}</span> : null}
      active={active}
      className={className}
      bodyClassName="flex flex-col"
    >
      <div className="flex shrink-0 items-center gap-2.5 border-b border-line px-3 py-2">
        <span className="text-[0.72rem] font-medium text-ink">{t('money.statement.sorted')}</span>
        <div
          role="progressbar"
          aria-label={t('money.statement.sorted')}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={sorted}
          className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-frost"
        >
          <div className={cn('h-full rounded-full transition-[width] duration-300 ease-out', sorted >= 100 ? 'bg-profit' : 'bg-violet')} style={{ width: `${sorted}%` }} />
        </div>
        <span className="num w-9 text-right text-[0.74rem] font-semibold text-ink">{percent(sorted / 100)}</span>
        <span className="num text-[0.68rem] text-quiet">{unit}</span>
      </div>
      {rows.length === 0 ? (
        <Empty>{t('money.statement.empty')}</Empty>
      ) : (
        <div ref={list} className="relative min-h-0 flex-1 overflow-y-auto overscroll-contain [scrollbar-width:thin]">
          <ol>
            {rows.map((row) => (
              <Row
                key={row.id}
                row={row}
                fresh={row.id === freshRow}
                category={category}
                answer={row.question ? answers[String(row.question.id)] : undefined}
                onAnswer={(optionId) => row.question && onAnswer(row.question.id, optionId)}
              />
            ))}
          </ol>
          {linesTotal > 0 && linesRead >= linesTotal && rows.length < linesTotal && (
            <p className="px-3 py-3 text-[0.72rem] leading-snug text-quiet">
              {t('money.statement.part', { n: number(rows.length), total: number(linesTotal) })}
            </p>
          )}
        </div>
      )}
    </Window>
  )
}
