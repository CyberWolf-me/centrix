// The "Tax & figures" window: what the calculators returned and what the tax rules say about
// this statement. Centrix never counts on its own, so every figure here names its calculator and
// every tax line names its rule, with the page it comes from.

import { motion, useReducedMotion } from 'motion/react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { ArrowUpRight, Calculator, Minus, Plus, Scale } from 'lucide-react'
import { TickMeter } from '@/components/watermelon/credit-usage-card'
import type { Lang } from '@/lib/api'
import type { LabelledFigure } from '@/lib/events'
import { money, number, percent } from '@/lib/format'
import { figureText, fullDate, pct, signed } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import { type CalcTile, host, type TaxRow } from './model'
import { Empty, Window } from './window'

/** Calculators that have a tile of their own; the others show on the readout. */
const INVEST = 'invest.compare'
const OWN = ['idle.idle_balance', 'debt.load', 'score.estimate', INVEST]

function byKey(figures: LabelledFigure[], key: string): LabelledFigure | undefined {
  return figures.find((f) => f.key === key)
}

/** An amount with its currency word small beside it, for tight columns. */
function Som({ value, lang }: { value: number; lang: Lang }) {
  return (
    <>
      {number(value)}
      <span className="ml-1 text-[0.62rem] font-normal text-quiet">{money(0, lang).replace(/^0\s?/, '')}</span>
    </>
  )
}

function Tile({ title, fresh, anchor, hint, children }: { title: string; fresh: boolean; anchor?: boolean; hint?: string; children: ReactNode }) {
  const still = useReducedMotion() ?? false
  return (
    <motion.section
      layout={!still}
      data-anchor={anchor ? 'calc-fresh' : undefined}
      initial={still ? false : { opacity: 0, y: 8, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      className={cn('rounded-xl border bg-white px-3 py-2 transition-[box-shadow,border-color] duration-500', fresh ? 'border-violet/50 ring-2 ring-violet/15' : 'border-line')}
      title={hint}
    >
      <h3 className="font-sans text-[0.7rem] leading-tight font-medium tracking-normal text-quiet">{title}</h3>
      {children}
    </motion.section>
  )
}

function Idle({ tile, lang, fresh }: { tile: CalcTile; lang: Lang; fresh: boolean }) {
  const { t } = useTranslation()
  const soms = tile.figures.filter((f) => f.unit === 'som')
  const main = byKey(tile.figures, 'idle') ?? soms[soms.length - 1]
  const rest = tile.figures.filter((f) => f !== main).slice(0, 2)
  if (!main) return null
  return (
    <Tile title={t('money.figures.idle')} fresh={fresh} anchor={fresh}>
      <p className="figure mt-1 text-[1.3rem] leading-none font-semibold text-ink">{money(main.value, lang)}</p>
      <dl className="mt-2 space-y-0.5">
        {rest.map((f) => (
          <div key={f.label} className="flex items-baseline justify-between gap-2 text-[0.68rem] leading-tight">
            <dt className="min-w-0 text-quiet">{f.label}</dt>
            <dd className="num shrink-0 font-medium whitespace-nowrap text-ink">{f.unit === 'som' ? <Som value={f.value} lang={lang} /> : figureText(f, lang)}</dd>
          </div>
        ))}
      </dl>
    </Tile>
  )
}

function Debt({ tile, fresh }: { tile: CalcTile; fresh: boolean }) {
  const { t } = useTranslation()
  const shares = tile.figures.filter((f) => f.unit === 'share')
  const main = byKey(tile.figures, 'dsti_confirmed') ?? shares[0]
  const cap = byKey(tile.figures, 'cap')?.value ?? 0.5
  if (!main) return null
  const max = Math.max(cap * 1.4, main.value * 1.1)
  return (
    <Tile title={t('money.figures.debt')} fresh={fresh} anchor={fresh}>
      <div className="mt-1 flex items-baseline justify-between gap-2">
        <p className="figure text-[1.3rem] leading-none font-semibold text-ink">{percent(main.value, 1)}</p>
        <p className="num text-[0.66rem] leading-tight text-quiet">{t('money.figures.debt.cap', { p: percent(cap) })}</p>
      </div>
      <TickMeter
        max={max}
        value={main.value}
        ticks={30}
        zones={[
          { until: cap * 0.7, solid: 'bg-profit', faint: 'bg-profit/20' },
          { until: cap, solid: 'bg-gold', faint: 'bg-gold/25' },
          { until: Infinity, solid: 'bg-loss', faint: 'bg-loss/20' },
        ]}
        className="mt-2 h-5"
      />
      <p className="mt-1.5 truncate text-[0.68rem] leading-tight text-quiet">{main.label}</p>
    </Tile>
  )
}

function Score({ tile, lang, fresh }: { tile: CalcTile; lang: Lang; fresh: boolean }) {
  const { t } = useTranslation()
  const main = byKey(tile.figures, 'points') ?? tile.figures.find((f) => f.unit === 'points')
  const factors = tile.figures.filter((f) => f !== main)
  if (!main) return null
  return (
    <Tile title={t('money.figures.score')} fresh={fresh} anchor={fresh} hint={t('money.figures.score.note')}>
      <p className="mt-1 flex items-baseline gap-1.5">
        <span className="figure text-[1.3rem] leading-none font-semibold text-ink">{number(main.value)}</span>
        <span className="num text-[0.7rem] text-quiet">{t('money.figures.score.of')}</span>
      </p>
      <ul className="mt-2 space-y-1">
        {factors.slice(0, 3).map((f) => (
          <li key={f.label} className="flex items-center gap-1.5 text-[0.68rem] leading-tight">
            {f.effect && (
              <span className={cn('grid size-3.5 shrink-0 place-items-center rounded-full', f.effect === '+' ? 'bg-profit-wash text-profit' : 'bg-loss-wash text-loss')}>
                {f.effect === '+' ? <Plus className="size-2.5" strokeWidth={3.5} aria-hidden="true" /> : <Minus className="size-2.5" strokeWidth={3.5} aria-hidden="true" />}
              </span>
            )}
            <span className="min-w-0 flex-1 truncate text-quiet">{f.label}</span>
            <span className="num shrink-0 font-medium text-ink">{figureText(f, lang)}</span>
          </li>
        ))}
      </ul>
      <p className="sr-only">{t('money.figures.score.note')}</p>
    </Tile>
  )
}

/** A year for the idle money in each place that publishes a yearly figure, beside inflation. */
function Invest({ tile, lang, fresh }: { tile: CalcTile; lang: Lang; fresh: boolean }) {
  const { t } = useTranslation()
  const amount = byKey(tile.figures, 'amount')
  const groups: string[] = []
  for (const f of tile.figures) {
    const group = f.key?.split('.')[0]
    if (group && group !== 'amount' && !groups.includes(group)) groups.push(group)
  }
  return (
    <Tile title={amount ? t('money.figures.invest.amount', { amount: money(amount.value, lang) }) : t('money.figures.invest')} fresh={fresh} anchor={fresh}>
      <dl className="mt-1.5 space-y-1">
        {groups.map((group) => {
          const yearly = byKey(tile.figures, `${group}.rate`)
          const year = byKey(tile.figures, `${group}.year`)
          const price = byKey(tile.figures, `${group}.price`)
          const back = byKey(tile.figures, `${group}.back`)
          const label = (yearly ?? price)?.label
          if (!label) return null
          const loss = group === 'inflation'
          return (
            <div key={group} className="flex items-baseline justify-between gap-2 text-[0.72rem] leading-tight">
              <dt className="min-w-0 truncate text-quiet">
                {label}
                {yearly && year && <span className="num ml-1 text-ink">{pct(yearly.value)}</span>}
              </dt>
              <dd className={cn('num shrink-0 font-semibold whitespace-nowrap', loss || (back && back.value < 0) ? 'text-rose-ink' : 'text-ink')}>
                {year ? (
                  <>
                    {loss ? '−' : '+'}
                    <Som value={year.value} lang={lang} />
                  </>
                ) : price && back ? (
                  t('money.figures.invest.gold', { price: signed(price.value), back: signed(back.value) })
                ) : yearly ? (
                  `${loss ? '−' : '+'}${pct(yearly.value)}`
                ) : null}
              </dd>
            </div>
          )
        })}
      </dl>
    </Tile>
  )
}

/** The newest calculation without a tile of its own, as a calculator's readout. */
function Readout({ tile, lang, fresh }: { tile: CalcTile; lang: Lang; fresh: boolean }) {
  const { t } = useTranslation()
  const figures = tile.figures.slice(0, 4)
  return (
    <div
      data-anchor={fresh ? 'calc-fresh' : undefined}
      className={cn('rounded-xl border bg-cloud px-3 py-2 transition-[box-shadow,border-color] duration-500', fresh ? 'border-violet/50 ring-2 ring-violet/15' : 'border-line')}
    >
      <p className="flex items-center gap-1.5 text-[0.68rem] leading-none font-medium text-quiet">
        <Calculator className="size-3 text-ink" aria-hidden="true" />
        {t(`money.tool.${tile.tool}`, { defaultValue: t('money.figures.calc') })}
      </p>
      <dl className={cn('mt-1.5 grid grid-cols-2 gap-x-3 gap-y-1.5', figures.length === 3 && '@[25rem]:grid-cols-3', figures.length > 3 && '@[25rem]:grid-cols-4')}>
        {figures.map((f) => (
          <div key={f.label} className="flex min-w-0 flex-col-reverse">
            <dt className="line-clamp-2 text-[0.64rem] leading-tight text-quiet">{f.label}</dt>
            <dd className="num truncate text-[0.82rem] leading-snug font-semibold text-ink">{f.unit === 'som' ? <Som value={f.value} lang={lang} /> : figureText(f, lang)}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

function Finding({ row, lang, fresh }: { row: TaxRow; lang: Lang; fresh: boolean }) {
  const { t } = useTranslation()
  const still = useReducedMotion() ?? false
  const refund = row.finding.kind === 'tuition_refund'
  const site = host(row.rule.source)
  return (
    <motion.li
      data-anchor={fresh ? 'tax-fresh' : undefined}
      initial={still ? false : { opacity: 0, y: 8, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
      className={cn('rounded-xl border bg-white px-3 py-2.5 transition-[box-shadow,border-color] duration-500', fresh ? 'border-rose/50 ring-2 ring-rose/15' : 'border-line')}
    >
      <p className="flex items-start gap-1.5 text-[0.76rem] leading-tight font-semibold text-ink">
        <span className="mt-[3px] size-1.5 shrink-0 rounded-full bg-rose" aria-hidden="true" />
        {t(`money.tax.kind.${row.finding.kind}`)}
      </p>
      <dl className="mt-2 space-y-1">
        <div className="flex items-baseline justify-between gap-2">
          <dt className="text-[0.68rem] leading-tight text-quiet">{t('money.tax.base')}</dt>
          <dd className="num text-[0.78rem] leading-tight font-medium whitespace-nowrap text-ink">
            <Som value={row.finding.base} lang={lang} />
          </dd>
        </div>
        <div className="flex items-baseline justify-between gap-2">
          <dt className="text-[0.68rem] leading-tight text-quiet">{t(refund ? 'money.tax.refund' : 'money.tax.tax')}</dt>
          <dd className={cn('num text-[0.78rem] leading-tight font-semibold whitespace-nowrap', refund ? 'text-profit' : 'text-ink')}>
            {refund ? '+' : ''}
            <Som value={row.finding.tax} lang={lang} />
          </dd>
        </div>
        {row.finding.due && (
          <div className="flex items-baseline justify-between gap-2">
            <dt className="text-[0.68rem] leading-tight text-quiet">{t('money.tax.when')}</dt>
            <dd className="num text-[0.74rem] leading-tight whitespace-nowrap text-ink">{t('money.tax.due', { date: fullDate(row.finding.due) })}</dd>
          </div>
        )}
      </dl>
      <p className="mt-2 border-t border-line pt-1.5 text-[0.66rem] leading-snug text-quiet">
        {row.rule.label}{' '}
        {row.rule.source && (
          <a href={row.rule.source} target="_blank" rel="noreferrer" className="mono inline-flex items-center gap-0.5 whitespace-nowrap text-sky hover:underline">
            {site}
            <ArrowUpRight className="size-3" aria-hidden="true" />
          </a>
        )}
      </p>
    </motion.li>
  )
}

export function FiguresWindow({
  calcs,
  taxes,
  freshCalc,
  freshTax,
  lang,
  active,
  className,
}: {
  calcs: CalcTile[]
  taxes: TaxRow[]
  freshCalc: string | null
  freshTax: string | null
  lang: Lang
  active: boolean
  className?: string
}) {
  const { t } = useTranslation()
  const own = OWN.filter((tool) => tool !== INVEST)
    .map((tool) => calcs.find((c) => c.tool === tool))
    .filter((c): c is CalcTile => Boolean(c))
  const invest = calcs.find((c) => c.tool === INVEST)
  const others = calcs.filter((c) => !OWN.includes(c.tool))
  const readout = others[others.length - 1]
  const empty = calcs.length === 0 && taxes.length === 0
  return (
    <Window
      id="figures"
      title={t('money.win.figures')}
      icon={<Scale className="size-4" aria-hidden="true" />}
      status={empty ? null : <span className="num">{number(calcs.length + taxes.length)}</span>}
      active={active}
      className={className}
      bodyClassName="bg-cloud/60"
    >
      {empty ? (
        <Empty>{t('money.figures.empty')}</Empty>
      ) : (
        <div className="@container flex h-full flex-col gap-2 overflow-y-auto overscroll-contain p-2.5 [scrollbar-width:thin]">
          {readout && <Readout tile={readout} lang={lang} fresh={freshCalc === readout.tool} />}
          {invest && <Invest tile={invest} lang={lang} fresh={freshCalc === INVEST} />}
          <div className="grid min-h-0 grid-cols-1 items-start gap-2 @[25rem]:grid-cols-2">
            <div className="space-y-2">
              {own.map((tile) =>
                tile.tool === 'idle.idle_balance' ? (
                  <Idle key={tile.tool} tile={tile} lang={lang} fresh={freshCalc === tile.tool} />
                ) : tile.tool === 'debt.load' ? (
                  <Debt key={tile.tool} tile={tile} fresh={freshCalc === tile.tool} />
                ) : (
                  <Score key={tile.tool} tile={tile} lang={lang} fresh={freshCalc === tile.tool} />
                ),
              )}
            </div>
            <ul className="space-y-2" aria-label={t('money.figures.taxes')}>
              {taxes.map((row) => (
                <Finding key={row.key} row={row} lang={lang} fresh={freshTax === row.key} />
              ))}
            </ul>
          </div>
        </div>
      )}
    </Window>
  )
}
