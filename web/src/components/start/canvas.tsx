// A looping mini canvas of the agent at work: windows on a dot field (map, a browser on
// stat.uz, the sums, the plan), three named cursors moving between them, and Centrix changing
// mood with each step. Built from our own parts; figures come from the worked example.

import { Check, FileText, Globe, Lock, Map as MapIcon, Sigma } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Centrix, CentrixSays, type CentrixMood } from '@/components/brand/centrix'
import { AgentCursor, type CursorRole } from '@/components/brand/cursor'
import { compact } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { useSamplePreview } from './hooks'

type Phase = 0 | 1 | 2 | 3 | 4
const STEP_MS = 3200
const PHASES: { mood: CentrixMood; log: string }[] = [
  { mood: 'search', log: 'start.log.map' },
  { mood: 'read', log: 'start.log.read' },
  { mood: 'count', log: 'start.log.count' },
  { mood: 'write', log: 'start.log.write' },
  { mood: 'celebrate', log: 'start.log.done' },
]

type Box = { x: number; y: number; w: number; h: number }
interface Layout {
  w: number
  h: number
  map: Box
  web: Box
  calc: Box
  plan: Box
  centrix: { x: number; y: number; size: number; bubble: boolean }
  /** Where each cursor is in each phase. */
  cursors: Record<Exclude<CursorRole, 'tax'>, [number, number][]>
}

const WIDE: Layout = {
  w: 1120,
  h: 560,
  map: { x: 32, y: 32, w: 440, h: 498 },
  web: { x: 504, y: 32, w: 360, h: 236 },
  calc: { x: 896, y: 32, w: 192, h: 262 },
  plan: { x: 504, y: 300, w: 300, h: 230 },
  centrix: { x: 860, y: 372, size: 150, bubble: true },
  cursors: {
    scout: [
      [250, 190],
      [180, 240],
      [120, 300],
      [90, 330],
      [400, 420],
    ],
    analyst: [
      [700, 500],
      [690, 160],
      [990, 230],
      [960, 260],
      [980, 270],
    ],
    writer: [
      [420, 480],
      [440, 470],
      [560, 520],
      [640, 410],
      [700, 470],
    ],
  },
}

const NARROW: Layout = {
  w: 360,
  h: 560,
  map: { x: 12, y: 12, w: 336, h: 210 },
  web: { x: 12, y: 236, w: 200, h: 150 },
  calc: { x: 224, y: 236, w: 124, h: 150 },
  plan: { x: 12, y: 398, w: 200, h: 150 },
  centrix: { x: 222, y: 404, size: 128, bubble: false },
  cursors: {
    scout: [
      [190, 120],
      [140, 150],
      [90, 190],
      [60, 200],
      [300, 190],
    ],
    analyst: [
      [230, 520],
      [120, 320],
      [240, 330],
      [236, 350],
      [240, 300],
    ],
    writer: [
      [180, 560],
      [200, 560],
      [60, 520],
      [110, 480],
      [150, 520],
    ],
  },
}

function still(): boolean {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

/** The loop runs while the canvas is on screen; a reduced-motion visitor sees the finished state. */
function usePhase(ref: React.RefObject<HTMLElement | null>): Phase {
  const [phase, setPhase] = useState<Phase>(() => (still() ? 4 : 0))
  const [visible, setVisible] = useState(false)
  useEffect(() => {
    if (still()) return
    const node = ref.current
    if (!node) return
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.25 })
    observer.observe(node)
    return () => observer.disconnect()
  }, [ref])
  useEffect(() => {
    if (!visible) return
    const timer = window.setInterval(() => setPhase((p) => ((p + 1) % 5) as Phase), STEP_MS)
    return () => window.clearInterval(timer)
  }, [visible])
  return phase
}

function useWidth(ref: React.RefObject<HTMLElement | null>): number {
  const [width, setWidth] = useState(0)
  useEffect(() => {
    const node = ref.current
    if (!node) return
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width))
    observer.observe(node)
    return () => observer.disconnect()
  }, [ref])
  return width
}

function Win({
  box,
  title,
  icon,
  live,
  done,
  dark,
  children,
}: {
  box: Box
  title: ReactNode
  icon: ReactNode
  live: boolean
  done: boolean
  dark?: boolean
  children: ReactNode
}) {
  return (
    <div
      className={cn(
        'absolute flex flex-col overflow-hidden rounded-[14px] border shadow-window transition-[box-shadow,border-color] duration-500',
        dark ? 'border-ink-soft bg-ink text-white' : 'border-line bg-white',
        live && 'border-violet/60 shadow-[0_0_0_4px_rgb(124_92_255/0.12),0_24px_48px_-24px_rgb(13_27_42/0.35)]',
      )}
      style={{ left: box.x, top: box.y, width: box.w, height: box.h }}
    >
      <div
        className={cn(
          'flex h-8 shrink-0 items-center gap-2 border-b px-3 text-[11.5px] font-semibold',
          dark ? 'border-white/10 text-white/80' : 'border-line bg-cloud text-ink',
        )}
      >
        <span className={cn('shrink-0', dark ? 'text-[#a9c8ff]' : 'text-quiet')}>{icon}</span>
        <span className="min-w-0 flex-1 truncate">{title}</span>
        <span
          className={cn(
            'size-2 shrink-0 rounded-full transition-colors',
            live ? 'animate-pulse bg-violet' : done ? 'bg-profit' : dark ? 'bg-white/20' : 'bg-line',
          )}
        />
      </div>
      <div className="relative min-h-0 flex-1">{children}</div>
    </div>
  )
}

// ---------------------------------------------------------------- the map window

const HEX_R = 15
const HEXES: { x: number; y: number; d: number; v: number }[] = (() => {
  const out: { x: number; y: number; d: number; v: number }[] = []
  const w = Math.sqrt(3) * HEX_R
  for (let row = -6; row <= 6; row++) {
    for (let col = -8; col <= 8; col++) {
      const x = col * w + (row % 2 ? w / 2 : 0)
      const y = row * HEX_R * 1.5
      const d = Math.hypot(x, y)
      if (d > 118) continue
      // A fixed field of residents: denser to the north-west, quieter by the river.
      const v = Math.max(0, Math.min(1, 0.55 + 0.35 * Math.sin(x / 40 + 1) * Math.cos(y / 50) - d / 400))
      out.push({ x, y, d, v })
    }
  }
  return out
})()

const HEX_PATH = (() => {
  const pts = Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i + Math.PI / 6
    return `${(Math.cos(a) * (HEX_R - 1.2)).toFixed(2)},${(Math.sin(a) * (HEX_R - 1.2)).toFixed(2)}`
  })
  return `M${pts.join('L')}Z`
})()

const RIVALS: { x: number; y: number; shape: 'circle' | 'square' | 'triangle' | 'diamond' }[] = [
  { x: -54, y: -40, shape: 'circle' },
  { x: 40, y: -62, shape: 'square' },
  { x: 72, y: 18, shape: 'circle' },
  { x: -30, y: 58, shape: 'triangle' },
  { x: 24, y: 70, shape: 'diamond' },
  { x: -86, y: 12, shape: 'square' },
  { x: 96, y: -30, shape: 'triangle' },
  { x: -10, y: -88, shape: 'circle' },
]

function Rival({ shape }: { shape: (typeof RIVALS)[number]['shape'] }) {
  const common = { fill: '#e5484d', stroke: '#fff', strokeWidth: 1.6 }
  if (shape === 'circle') return <circle r="5.5" {...common} />
  if (shape === 'square') return <rect x="-5" y="-5" width="10" height="10" rx="1.5" {...common} />
  if (shape === 'triangle') return <path d="M0 -6.5 L6.2 5 L-6.2 5 Z" {...common} strokeLinejoin="round" />
  return <path d="M0 -6.5 L6.5 0 L0 6.5 L-6.5 0 Z" {...common} strokeLinejoin="round" />
}

function MapBody({ on, phase, compactView }: { on: boolean; phase: Phase; compactView: boolean }) {
  const { t } = useTranslation()
  const lit = phase === 0 || phase === 4 || phase > 0
  return (
    <div className="absolute inset-0 bg-[#f4f6f8]">
      <svg viewBox="-160 -120 320 240" className="absolute inset-0 size-full" preserveAspectRatio="xMidYMid slice">
        {/* streets */}
        <g stroke="#fff" strokeWidth="7" fill="none" strokeLinecap="round">
          <path d="M-170 -30 C -60 -40 40 -10 170 -50" />
          <path d="M-40 -130 C -30 -30 -60 60 -50 130" />
          <path d="M60 -130 C 50 -20 80 60 120 130" />
          <path d="M-170 80 C -60 60 60 90 170 60" />
        </g>
        <g>
          {HEXES.map((hex, i) => (
            <path
              key={i}
              d={HEX_PATH}
              transform={`translate(${hex.x} ${hex.y})`}
              fill="#1463ff"
              style={{
                opacity: lit && on ? 0.12 + hex.v * 0.55 : lit ? 0.1 + hex.v * 0.45 : 0,
                transition: `opacity 0.6s ease ${on ? hex.d * 6 : 0}ms`,
              }}
            />
          ))}
        </g>
        {/* walking rings */}
        <circle r="62" fill="none" stroke="#0d1b2a" strokeOpacity="0.35" strokeWidth="1.2" strokeDasharray="3 4" />
        <circle r="112" fill="none" stroke="#0d1b2a" strokeOpacity="0.25" strokeWidth="1.2" strokeDasharray="3 4" />
        {/* anchors */}
        {[
          [-70, -78, 'M'],
          [88, 52, 'B'],
          [-96, 70, 'S'],
        ].map(([x, y, letter]) => (
          <g key={letter as string} transform={`translate(${x} ${y})`}>
            <rect x="-8" y="-8" width="16" height="16" rx="5" fill="#0d1b2a" />
            <text y="3.6" textAnchor="middle" fontSize="10" fontWeight="700" fill="#fff" fontFamily="Golos Text Variable, sans-serif">
              {letter}
            </text>
          </g>
        ))}
        {/* competitors */}
        {RIVALS.map((rival, i) => (
          <motion.g
            key={i}
            initial={false}
            animate={{ scale: on || phase > 0 ? 1 : 0, opacity: on || phase > 0 ? 1 : 0 }}
            transition={{ type: 'spring', stiffness: 400, damping: 18, delay: on ? 0.5 + i * 0.18 : 0 }}
            style={{ x: rival.x, y: rival.y }}
          >
            <Rival shape={rival.shape} />
          </motion.g>
        ))}
        {/* the spot */}
        <circle r="10" fill="#1463ff" opacity="0.25" className="animate-ping" style={{ transformBox: 'fill-box', transformOrigin: 'center' }} />
        <path d="M0 2 C -7 -6 -9 -10 -9 -14 a9 9 0 0 1 18 0 c0 4 -2 8 -9 16 Z" fill="#0d1b2a" stroke="#fff" strokeWidth="1.6" />
        <circle cy="-14" r="3.4" fill="#a9c8ff" />
      </svg>
      <div className="absolute bottom-2.5 left-2.5 flex items-center gap-2 rounded-full bg-white/95 py-1 pr-3 pl-1 text-[11px] font-semibold text-ink shadow-card">
        <span className="grid h-5 min-w-5 place-items-center rounded-full bg-loss px-1 text-white">
          {on || phase > 0 ? RIVALS.length : 0}
        </span>
        {t('start.canvas.rivals')}
        {!compactView && <span className="font-normal text-quiet">· {t('start.canvas.walk')}</span>}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- browser, sums, plan

function WebBody({ on, done, compactView }: { on: boolean; done: boolean; compactView: boolean }) {
  const { t } = useTranslation()
  const rows = ['start.canvas.stat', 'start.canvas.wage']
  return (
    <div className="absolute inset-0 flex flex-col">
      <div className="mx-2.5 mt-2.5 flex h-6 items-center gap-1.5 rounded-md bg-cloud px-2 text-[10.5px] text-quiet ring-1 ring-line">
        <Lock className="size-3 shrink-0 text-profit" aria-hidden="true" />
        <span className="mono truncate">
          stat.uz/<span className="text-ink">{compactView ? 'tuman' : 'en/official-statistics/district'}</span>
        </span>
      </div>
      <div className="flex-1 space-y-2 px-3 pt-3">
        <div className="h-2.5 w-2/3 rounded-full bg-ink/80" />
        <div className="h-1.5 w-full rounded-full bg-line" />
        <div className="h-1.5 w-5/6 rounded-full bg-line" />
        {rows.map((key, i) => (
          <div
            key={key}
            className={cn(
              'flex items-center justify-between gap-2 rounded-md px-1.5 py-1 transition-colors duration-500',
              (on || done) && 'bg-violet-wash',
            )}
            style={{ transitionDelay: on ? `${400 + i * 500}ms` : '0ms' }}
          >
            <span className="truncate text-[10.5px] font-medium text-ink">{t(key)}</span>
            <span
              className={cn('h-2 shrink-0 rounded-full transition-all duration-500', on || done ? 'w-10 bg-violet' : 'w-8 bg-line')}
              style={{ transitionDelay: on ? `${600 + i * 500}ms` : '0ms' }}
            />
          </div>
        ))}
        {!compactView && (
          <>
            <div className="h-1.5 w-4/5 rounded-full bg-line" />
            <div className="h-1.5 w-3/5 rounded-full bg-line" />
          </>
        )}
      </div>
    </div>
  )
}

function useCountUp(target: number, run: boolean, ms = 1600): number {
  const [value, setValue] = useState(run ? 0 : target)
  useEffect(() => {
    if (!run || still()) {
      setValue(target)
      return
    }
    let frame = 0
    const start = performance.now()
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / ms)
      setValue(target * (1 - Math.pow(1 - p, 3)))
      if (p < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [target, run, ms])
  return value
}

function CalcBody({ on, done, compactView }: { on: boolean; done: boolean; compactView: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const preview = useSamplePreview()
  const expected = preview.data?.results.model.scenarios.find((s) => s.name === 'expected')
  const sales = expected?.sales ?? 108_000_000
  const profit = expected?.profit_after_loan ?? 0
  const costs = sales - (expected?.profit_before_loan ?? sales * 0.7)
  const shownSales = useCountUp(sales, on)
  const shownCosts = useCountUp(costs, on, 1900)
  const shownProfit = useCountUp(profit, on, 2300)
  const visible = on || done
  const rows: [string, number, string][] = [
    ['start.canvas.sales', shownSales, 'text-[#cfdfff]'],
    ['start.canvas.costs', -shownCosts, 'text-[#cfdfff]'],
  ]
  return (
    <div className="absolute inset-0 flex flex-col justify-between p-3">
      <div className="space-y-2">
        {rows.map(([key, value, color]) => (
          <div key={key} className={cn('transition-opacity duration-300', visible ? 'opacity-100' : 'opacity-30')}>
            <p className="text-[10px] text-white/55">{t(key)}</p>
            <p className={cn('mono text-[12px] leading-tight', color)}>{visible ? compact(value, lang) : '—'}</p>
          </div>
        ))}
      </div>
      <div className="rounded-lg bg-white/[0.06] p-2 ring-1 ring-white/10">
        <p className="text-[10px] text-white/60">{t('start.canvas.profit')}</p>
        <p className={cn('figure leading-none font-semibold text-[#a9c8ff]', compactView ? 'text-[15px]' : 'text-[22px]')}>
          {visible && expected ? compact(shownProfit, lang) : '—'}
        </p>
      </div>
    </div>
  )
}

function PlanBody({ on, done }: { on: boolean; done: boolean }) {
  const { t } = useTranslation()
  const lines = [0.9, 0.75, 0.95, 0.6, 0.85]
  return (
    <div className="absolute inset-0 p-3.5">
      <p className="truncate font-heading text-[12.5px] font-semibold text-ink">{t('start.example.who')}</p>
      <div className="mt-2.5 space-y-1.5">
        {lines.map((w, i) => (
          <div key={i} className="h-1.5 rounded-full bg-line">
            <div
              className="h-full rounded-full bg-ink/70 transition-[width] ease-out"
              style={{
                width: on || done ? `${w * 100}%` : '0%',
                transitionDuration: on ? '500ms' : '0ms',
                transitionDelay: on ? `${200 + i * 380}ms` : '0ms',
              }}
            />
          </div>
        ))}
      </div>
      <div className="mt-3 flex h-10 items-end gap-1.5">
        {[0.35, 0.55, 0.5, 0.75, 0.68, 0.9].map((h, i) => (
          <div
            key={i}
            className="flex-1 rounded-t-[3px] bg-brand transition-[height] duration-500"
            style={{ height: on || done ? `${h * 100}%` : '8%', transitionDelay: on ? `${1700 + i * 90}ms` : '0ms' }}
          />
        ))}
      </div>
      <motion.div
        initial={false}
        animate={{ opacity: done ? 1 : 0, scale: done ? 1 : 0.8, y: done ? 0 : 6 }}
        transition={{ type: 'spring', stiffness: 380, damping: 22 }}
        className="absolute right-3 bottom-3 inline-flex items-center gap-1.5 rounded-full bg-profit px-2.5 py-1 text-[11px] font-semibold text-white shadow-card"
      >
        <Check className="size-3.5" aria-hidden="true" />
        {t('start.canvas.ready')}
      </motion.div>
    </div>
  )
}

// ---------------------------------------------------------------- the canvas

export function AgentCanvas() {
  const { t } = useTranslation()
  const frame = useRef<HTMLDivElement>(null)
  const width = useWidth(frame)
  const phase = usePhase(frame)
  const layout = width && width < 640 ? NARROW : WIDE
  const scale = width ? width / layout.w : 1
  const narrow = layout === NARROW
  const { mood, log } = PHASES[phase]

  return (
    <div>
      <div
        ref={frame}
        role="img"
        aria-label={t('start.canvas.label')}
        className="dotgrid relative overflow-hidden rounded-[1.75rem] border border-line bg-cloud"
        style={{ height: width ? layout.h * scale : undefined, aspectRatio: width ? undefined : '2 / 1' }}
      >
        {width > 0 && (
          <div className="absolute top-0 left-0 origin-top-left" style={{ width: layout.w, height: layout.h, transform: `scale(${scale})` }}>
            <Win box={layout.map} title={t('start.canvas.map')} icon={<MapIcon className="size-3.5" />} live={phase === 0} done={phase > 0}>
              <MapBody on={phase === 0} phase={phase} compactView={narrow} />
            </Win>
            <Win
              box={layout.web}
              title={<span className="mono font-medium">stat.uz</span>}
              icon={<Globe className="size-3.5" />}
              live={phase === 1}
              done={phase > 1}
            >
              <WebBody on={phase === 1} done={phase > 1} compactView={narrow} />
            </Win>
            <Win box={layout.calc} title={t('start.canvas.calc')} icon={<Sigma className="size-3.5" />} live={phase === 2} done={phase > 2} dark>
              <CalcBody on={phase === 2} done={phase > 2} compactView={narrow} />
            </Win>
            <Win box={layout.plan} title={t('start.canvas.plan')} icon={<FileText className="size-3.5" />} live={phase === 3} done={phase > 3}>
              <PlanBody on={phase === 3} done={phase > 3} />
            </Win>

            <div className="absolute" style={{ left: layout.centrix.x, top: layout.centrix.y }}>
              {layout.centrix.bubble && (
                <CentrixSays tail="bottom" className="absolute bottom-[calc(100%-0.25rem)] left-2 w-60 text-[13px]">
                  {t(log)}
                </CentrixSays>
              )}
              <Centrix mood={mood} size={layout.centrix.size} />
            </div>

            <AgentCursor role="scout" label={t('money.cursor.scout')} x={layout.cursors.scout[phase][0]} y={layout.cursors.scout[phase][1]} />
            <AgentCursor
              role="analyst"
              label={t('money.cursor.analyst')}
              x={layout.cursors.analyst[phase][0]}
              y={layout.cursors.analyst[phase][1]}
            />
            <AgentCursor role="writer" label={t('money.cursor.writer')} x={layout.cursors.writer[phase][0]} y={layout.cursors.writer[phase][1]} />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center gap-3 px-1" aria-hidden="true">
        <ol className="flex gap-1">
          {PHASES.map((_, i) => (
            <li
              key={i}
              className={cn('h-1.5 rounded-full transition-all duration-500', i === phase ? 'w-6 bg-violet' : i < phase ? 'w-1.5 bg-ink/40' : 'w-1.5 bg-ink/15')}
            />
          ))}
        </ol>
        <p className="mono min-w-0 truncate text-[0.82rem] text-quiet">
          <span className="text-violet-ink">●</span> {t(log)}
        </p>
      </div>
    </div>
  )
}
