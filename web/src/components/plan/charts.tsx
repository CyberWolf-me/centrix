// The two charts of the printed plan, drawn the same way on the page: monthly profit in each
// scenario, and what is left of the loan at the end of each year. They plot figures the
// calculators returned; nothing is worked out here beyond placing them on the drawing.

import { useSyncExternalStore } from 'react'
import { useTranslation } from 'react-i18next'
import type { BusinessView, Lang, ScenarioName } from '@/lib/api'
import { scenario } from '@/lib/business'
import { compactParts } from '@/lib/format'
import { useLang } from '@/lib/i18n'

// Checked with the dataviz palette validator on white: both pass CVD and contrast.
const LAPIS = '#c2f03a' // brand; with violet it passes the palette validator (CVD, normal vision)
const SECOND = '#7c5cff'
const INK = '#0d1b2a'
const LINE = '#dde3ea'
const SCENARIOS: ScenarioName[] = ['bad', 'expected', 'good']

// On a phone the drawing gets a narrower canvas, so its words stay readable instead of shrinking.
const NARROW = '(max-width: 639px)'
function subscribe(change: () => void) {
  const query = window.matchMedia(NARROW)
  query.addEventListener('change', change)
  return () => query.removeEventListener('change', change)
}
function useCanvasWidth(): number {
  return useSyncExternalStore(subscribe, () => (window.matchMedia(NARROW).matches ? 360 : 680), () => 680)
}

function niceStep(span: number, ticks = 4): number {
  const raw = span / ticks
  const power = raw >= 1 ? 10 ** (String(Math.floor(raw)).length - 1) : 1
  for (const step of [1, 2, 2.5, 5, 10]) if (step * power >= raw) return step * power
  return 10 * power
}

/** "200 mln" on an axis, "22,9" on a bar; the unit is said once in the caption. */
function short(value: number, lang: Lang): string {
  return compactParts(value, lang).text
}
function axis(value: number, lang: Lang): string {
  if (value === 0) return '0'
  const { text, unit } = compactParts(value, lang)
  return /\s/.test(unit) ? `${text} ${unit.split(/\s/)[0]}` : text
}

function Caption({ title, unit, legend }: { title: string; unit: string; legend?: [string, string][] }) {
  return (
    <figcaption className="mb-2">
      <span className="flex flex-wrap items-baseline justify-between gap-x-6">
        <span className="font-heading text-[0.98rem] font-semibold text-ink">{title}</span>
        <span className="text-[0.8rem] text-quiet">{unit}</span>
      </span>
      {legend && (
        <span className="mt-1.5 flex flex-wrap gap-x-5 gap-y-1 text-[0.8rem] text-quiet">
          {legend.map(([label, color]) => (
            <span key={label} className="inline-flex items-center gap-1.5">
              <span className="size-2.5 rounded-[3px]" style={{ background: color }} aria-hidden="true" />
              {label}
            </span>
          ))}
        </span>
      )}
    </figcaption>
  )
}

function Bar({ x, width, zero, top, color }: { x: number; width: number; zero: number; top: number; color: string }) {
  const r = Math.min(4, width / 2, Math.abs(top - zero))
  const up = top <= zero
  const d = up
    ? `M${x},${zero} V${top + r} Q${x},${top} ${x + r},${top} H${x + width - r} Q${x + width},${top} ${x + width},${top + r} V${zero} Z`
    : `M${x},${zero} V${top - r} Q${x},${top} ${x + r},${top} H${x + width - r} Q${x + width},${top} ${x + width},${top - r} V${zero} Z`
  return <path d={d} fill={color} />
}

export function ProfitChart({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const withLoan = scenario(view, 'expected').loan_payment > 0
  const series: { label: string; color: string; values: number[] }[] = [
    {
      label: t('plan.chart.before'),
      color: LAPIS,
      values: SCENARIOS.map((name) => scenario(view, name).profit_before_loan),
    },
    ...(withLoan
      ? [
          {
            label: t('plan.chart.after'),
            color: SECOND,
            values: SCENARIOS.map((name) => scenario(view, name).profit_after_loan),
          },
        ]
      : []),
  ]
  const all = series.flatMap((s) => s.values)
  const step = niceStep(Math.max(...all, 0) - Math.min(...all, 0) || 1)
  const low = Math.min(0, Math.floor(Math.min(...all) / step) * step)
  const high = Math.max(step, Math.ceil(Math.max(...all) / step) * step)
  const width = useCanvasWidth()
  const [height, left, right, top, bottom] = [width < 680 ? 230 : 250, width < 680 ? 50 : 64, 8, 22, 34]
  const y = (v: number) => top + ((high - v) / (high - low)) * (height - top - bottom)
  const ticks: number[] = []
  for (let v = low; v <= high + 1e-6; v += step) ticks.push(v)
  const group = (width - left - right) / 3
  const barW = Math.min(54, (group * 0.66) / series.length)
  const unit = compactParts(Math.max(...all.map(Math.abs), 1), lang).unit

  return (
    <figure className="my-2">
      <Caption
        title={t('plan.chart.profit')}
        unit={`${unit}, ${t('common.perMonth')}`}
        legend={series.length > 1 ? series.map((s) => [s.label, s.color]) : undefined}
      />
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={t('plan.chart.profit')} className="block h-auto w-full overflow-visible">
        {ticks.map((v) => (
          <g key={v}>
            <line x1={left} x2={width - right} y1={y(v)} y2={y(v)} stroke={v === 0 ? INK : LINE} strokeWidth={v === 0 ? 1.2 : 1} />
            <text x={left - 8} y={y(v) + 3.5} textAnchor="end" className="fill-quiet text-[9px]">
              {axis(v, lang)}
            </text>
          </g>
        ))}
        {SCENARIOS.map((name, i) => {
          const cx = left + group * i + group / 2
          const start = cx - (barW * series.length + 4 * (series.length - 1)) / 2
          return (
            <g key={name}>
              {series.map((s, j) => {
                const x = start + j * (barW + 4)
                const v = s.values[i]
                return (
                  <g key={s.label}>
                    <Bar x={x} width={barW} zero={y(0)} top={y(v)} color={s.color} />
                    <text
                      x={x + barW / 2}
                      y={v >= 0 ? y(v) - 6 : y(v) + 13}
                      textAnchor="middle"
                      className="num fill-ink text-[10px] font-semibold"
                    >
                      {short(v, lang)}
                    </text>
                  </g>
                )
              })}
              <text x={cx} y={height - 10} textAnchor="middle" className="fill-ink text-[10.5px] font-medium">
                {t(`scenario.${name}`)}
              </text>
            </g>
          )
        })}
      </svg>
    </figure>
  )
}

export function BalanceChart({ view }: { view: BusinessView }) {
  const { t } = useTranslation()
  const lang = useLang()
  const width = useCanvasWidth()
  const schedule = view.results.model.loan_schedule
  if (!schedule || schedule.rows.length === 0) return null
  // The balance at the start and at the end of each year, as in the plan's yearly table.
  const ends = schedule.rows.filter((_, i) => (i + 1) % 12 === 0 || i === schedule.rows.length - 1)
  const points = [schedule.amount, ...ends.map((row) => row.balance)]
  const step = niceStep(schedule.amount)
  const high = Math.ceil(schedule.amount / step) * step
  const [height, left, right, top, bottom] = [width < 680 ? 210 : 230, width < 680 ? 50 : 64, 24, 24, 34]
  const x = (i: number) => left + ((width - left - right) * i) / Math.max(1, points.length - 1)
  const y = (v: number) => top + ((high - v) / high) * (height - top - bottom)
  const ticks: number[] = []
  for (let v = 0; v <= high + 1e-6; v += step) ticks.push(v)
  const line = points.map((v, i) => `${x(i)},${y(v)}`).join(' ')
  const every = points.length <= 11 ? 1 : 2

  return (
    <figure className="my-2">
      <Caption title={t('plan.chart.balance')} unit={compactParts(schedule.amount, lang).unit} />
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={t('plan.chart.balance')} className="block h-auto w-full overflow-visible">
        {ticks.map((v) => (
          <g key={v}>
            <line x1={left} x2={width - right} y1={y(v)} y2={y(v)} stroke={v === 0 ? INK : LINE} strokeWidth={v === 0 ? 1.2 : 1} />
            <text x={left - 8} y={y(v) + 3.5} textAnchor="end" className="fill-quiet text-[9px]">
              {axis(v, lang)}
            </text>
          </g>
        ))}
        <polygon points={`${x(0)},${y(0)} ${line} ${x(points.length - 1)},${y(0)}`} fill={LAPIS} fillOpacity={0.1} />
        <polyline points={line} fill="none" stroke={LAPIS} strokeWidth={2.4} strokeLinejoin="round" strokeLinecap="round" />
        {points.map((v, i) => (
          <g key={i}>
            <circle cx={x(i)} cy={y(v)} r={4.5} fill={LAPIS} stroke="#fff" strokeWidth={2} />
            {(i % every === 0 || i === points.length - 1) && (
              <>
                {v > 0 && (
                  <text x={x(i)} y={y(v) - 10} textAnchor="middle" className="num fill-ink text-[10px] font-semibold">
                    {short(v, lang)}
                  </text>
                )}
                <text x={x(i)} y={height - 10} textAnchor="middle" className="fill-ink text-[10.5px] font-medium">
                  {i === 0 ? t('plan.chart.start') : t('plan.chart.year', { n: i })}
                </text>
              </>
            )}
          </g>
        ))}
      </svg>
    </figure>
  )
}
