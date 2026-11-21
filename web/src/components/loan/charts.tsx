import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Panel } from '@/components/app/parts'
import type { Lang, LoanSchedule, ScheduleRow } from '@/lib/api'
import { compact, compactParts, money } from '@/lib/format'
import { useLang } from '@/lib/i18n'

// Checked with the dataviz palette validator (light surface): both pass CVD and contrast.
const LAPIS = '#c2f03a' // brand; with violet it passes the palette validator (CVD, normal vision)
const INTEREST = '#7c5cff'
const GRID = '#dde3ea'
const AXIS = '#5a6878'

/** "200 mln" on an axis: the scale word without the currency. */
function axisMoney(value: number, lang: Lang): string {
  if (value === 0) return '0'
  const parts = compactParts(value, lang)
  const unit = parts.unit
  const text = parts.text.replace(/(,\d*?)0+$/, '$1').replace(/,$/, '')
  const word = unit.split(/\s/)[0]
  return /\s/.test(unit) ? `${text} ${word}` : text
}

function useAnimate(): boolean {
  // Charts draw still on arrival and only move when the owner changes something.
  const [animate, setAnimate] = useState(false)
  useEffect(() => {
    const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (still) return
    const timer = setTimeout(() => setAnimate(true), 50)
    return () => clearTimeout(timer)
  }, [])
  return animate
}

function Swatch({ color }: { color: string }) {
  return <span className="inline-block size-2.5 shrink-0 rounded-[3px]" style={{ background: color }} aria-hidden="true" />
}

function MonthTip({ active, payload }: { active?: boolean; payload?: { payload: ScheduleRow }[] }) {
  const { t } = useTranslation()
  const lang = useLang()
  if (!active || !payload?.length) return null
  const row = payload[0].payload
  const line = (label: string, value: number, color?: string, strong?: boolean) => (
    <div className="flex items-center justify-between gap-6">
      <span className="flex items-center gap-2 text-quiet">
        {color ? <Swatch color={color} /> : <span className="inline-block size-2.5" />}
        {label}
      </span>
      <span className={strong ? 'num font-semibold text-ink' : 'num text-ink'}>{money(value, lang)}</span>
    </div>
  )
  return (
    <div className="min-w-60 rounded-2xl border border-line bg-white px-4 py-3 text-[0.85rem] shadow-lift">
      <p className="mb-2 font-semibold text-ink">{t('loanpage.month', { n: row.month })}</p>
      <div className="space-y-1.5">
        {line(t('loanpage.paymentShort'), row.payment, undefined, true)}
        {line(t('loanpage.principal'), row.principal, LAPIS)}
        {line(t('loanpage.interest'), row.interest, INTEREST)}
        <div className="my-1 border-t border-line" />
        {line(t('loanpage.balance'), row.balance)}
      </div>
    </div>
  )
}

/** The debt month by month: what is left, and what each payment is made of. */
export function DebtCharts({ schedule }: { schedule: LoanSchedule }) {
  const { t } = useTranslation()
  const lang = useLang()
  const animate = useAnimate()
  const rows = schedule.rows
  const months = rows.length
  const every = months > 72 ? 12 : months > 24 ? 6 : months > 12 ? 3 : 1
  const ticks = rows.map((r) => r.month).filter((m) => m % every === 0 || m === 1)
  const tick = { fill: AXIS, fontSize: 12 }
  const yWidth = 70
  // Thin bars still read as one stack when months are many; a gap only where there is room.
  const gap = months <= 60 ? 1 : 0

  return (
    <Panel
      title={t('loanpage.chart.title')}
      hint={t('loanpage.chart.summary', {
        months,
        total: compact(schedule.total_paid, lang),
        interest: compact(schedule.total_interest, lang),
      })}
      className="min-w-0"
    >
      <p className="font-heading text-[0.95rem] font-semibold text-ink">{t('loanpage.chart.hint')}</p>
      <div className="mt-3 h-[250px]" role="img" aria-label={t('loanpage.chart.hint')}>
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={rows} syncId="loan" margin={{ top: 6, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis
              dataKey="month"
              ticks={ticks}
              tick={tick}
              tickLine={false}
              axisLine={{ stroke: GRID }}
              interval="preserveStartEnd"
            />
            <YAxis
              width={yWidth}
              tick={tick}
              tickLine={false}
              axisLine={false}
              tickFormatter={(v: number) => axisMoney(v, lang)}
            />
            <Tooltip content={<MonthTip />} cursor={{ stroke: '#0d1b2a', strokeOpacity: 0.25, strokeWidth: 1 }} />
            <Area
              type="monotone"
              dataKey="balance"
              stroke={LAPIS}
              strokeWidth={2}
              fill={LAPIS}
              fillOpacity={0.12}
              isAnimationActive={animate}
              animationDuration={600}
              activeDot={{ r: 5, fill: LAPIS, stroke: '#fff', strokeWidth: 2 }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-7 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-2">
        <p className="font-heading text-[0.95rem] font-semibold text-ink">{t('loanpage.chart.split')}</p>
        <ul className="flex gap-5 text-[0.85rem] text-quiet">
          <li className="flex items-center gap-2">
            <Swatch color={LAPIS} />
            {t('loanpage.principal')}
          </li>
          <li className="flex items-center gap-2">
            <Swatch color={INTEREST} />
            {t('loanpage.interest')}
          </li>
        </ul>
      </div>
      <div className="mt-3 h-[190px]" role="img" aria-label={t('loanpage.chart.split')}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} syncId="loan" margin={{ top: 6, right: 8, bottom: 0, left: 0 }} barCategoryGap="22%">
            <CartesianGrid vertical={false} stroke={GRID} />
            <XAxis
              dataKey="month"
              ticks={ticks}
              tick={tick}
              tickLine={false}
              axisLine={{ stroke: GRID }}
              interval="preserveStartEnd"
            />
            <YAxis
              width={yWidth}
              tick={tick}
              tickLine={false}
              axisLine={false}
              tickFormatter={(v: number) => axisMoney(v, lang)}
            />
            <Tooltip content={<MonthTip />} cursor={{ fill: 'rgb(13 27 42 / 0.05)' }} />
            <Bar
              dataKey="principal"
              stackId="pay"
              fill={LAPIS}
              stroke="#fff"
              strokeWidth={gap * 2}
              maxBarSize={16}
              isAnimationActive={animate}
              animationDuration={500}
            />
            <Bar
              dataKey="interest"
              stackId="pay"
              fill={INTEREST}
              stroke="#fff"
              strokeWidth={gap * 2}
              radius={[4, 4, 0, 0]}
              maxBarSize={16}
              isAnimationActive={animate}
              animationDuration={500}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="mt-1 text-right text-[0.78rem] text-quiet">{t('loanpage.monthAxis')}</p>
    </Panel>
  )
}
