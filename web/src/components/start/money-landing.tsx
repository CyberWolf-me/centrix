// Mizon's landing, in the same language as the opening assistant's page: a hero with one
// prompt-like card (who it is for, the salary or the kind of business), Mizon beside it; a looping
// canvas of the review at work; a bento of what you get; a dark last call; the fine print.

import {
  ArrowRight,
  BookOpenCheck,
  Briefcase,
  Calculator,
  Check,
  FileText,
  Globe,
  Lock,
  Mic,
  PiggyBank,
  Play,
  Rocket,
  ShieldCheck,
  Sigma,
  Sparkles,
  Store,
  TrendingUp,
  Undo2,
  UserRound,
  Wallet,
} from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { AgentCursor, type CursorRole } from '@/components/brand/cursor'
import { Logo } from '@/components/brand/logo'
import { Mizon, MizonSays, type MizonMood } from '@/components/brand/mizon'
import { MerchantLogo } from '@/components/brand/merchant'
import { FluidTabs } from '@/components/watermelon/fluid-tabs'
import { compact, compactParts, money, number } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import { cn } from '@/lib/utils'
import { LanguageSwitch } from './language'

export type Who = 'personal' | 'business'
export type Biz = 'self_employed' | 'yatt' | 'llc' | 'none'

const SALARIES = [4_000_000, 6_000_000, 9_000_000, 14_500_000]
const BIZ: { id: Biz; icon: ReactNode }[] = [
  { id: 'self_employed', icon: <Calculator className="size-4" /> },
  { id: 'yatt', icon: <Mic className="size-4" /> },
  { id: 'llc', icon: <Store className="size-4" /> },
  { id: 'none', icon: <Rocket className="size-4" /> },
]

function Bubble({ line, tail, className }: { line: string; tail: 'left' | 'bottom'; className?: string }) {
  return (
    <div className={cn('min-w-0', className)}>
      <AnimatePresence mode="wait" initial={false}>
        <motion.div
          key={line}
          initial={{ opacity: 0, y: 6, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -4 }}
          transition={{ duration: 0.2 }}
        >
          <MizonSays tail={tail} className="text-[0.95rem]">
            <span aria-live="polite">{line}</span>
          </MizonSays>
        </motion.div>
      </AnimatePresence>
    </div>
  )
}

// ---------------------------------------------------------------- the hero

export function MoneyHero(props: {
  who: Who
  onWho: (who: Who) => void
  salary: string
  onSalary: (text: string) => void
  biz: Biz | null
  onBiz: (biz: Biz) => void
  onNext: () => void
  onExample: () => void
  exampleBusy: boolean
  failed: boolean
  mood: MizonMood
  line: string
}) {
  const { t } = useTranslation()
  const salaryValue = Number(props.salary.replace(/\D/g, '')) || 0
  const ready = props.who === 'personal' ? salaryValue > 0 : props.biz !== null
  const chip = (active: boolean) =>
    cn(
      'inline-flex h-10 items-center gap-2 rounded-full border pr-4 pl-2 text-[0.92rem] font-medium transition-[background-color,border-color,transform] duration-200 active:scale-[0.97]',
      active ? 'border-brand bg-brand-wash text-ink' : 'border-line bg-cloud text-ink hover:border-ink/25 hover:bg-white',
    )

  return (
    <section className="relative mx-auto grid max-w-[76rem] gap-x-10 gap-y-6 px-4 pt-6 pb-16 sm:px-8 sm:pt-10 lg:grid-cols-[minmax(0,1fr)_19rem] lg:pt-14">
      <div className="min-w-0">
        <p className="inline-flex items-center gap-2 rounded-full border border-line bg-white/80 py-1 pr-3.5 pl-1.5 text-[0.85rem] font-medium text-ink shadow-card backdrop-blur">
          <span className="grid size-6 place-items-center rounded-full bg-violet-wash text-violet-ink">
            <Sparkles className="size-3.5" aria-hidden="true" />
          </span>
          {t('home.l.badge')}
        </p>
        <h1 className="mt-5 text-[clamp(2.3rem,5.4vw,4.3rem)] leading-[0.98] font-semibold tracking-[-0.045em] text-ink">
          {t('home.l.title.a')}
          <br />
          <span className="text-brand-strong">{t('home.l.title.b')}</span>
        </h1>
        <p className="mt-5 max-w-[58ch] text-[1.05rem] leading-relaxed text-quiet sm:text-[1.12rem]">{t('home.l.lead')}</p>

        <div className="mt-6 flex items-end gap-2 lg:hidden">
          <Mizon mood={props.mood} size={84} look="up" className="-mb-2 shrink-0" />
          <Bubble line={props.line} className="mb-6" tail="left" />
        </div>

        <form
          onSubmit={(event) => {
            event.preventDefault()
            if (ready) props.onNext()
          }}
          className="relative mt-5 rounded-[1.6rem] border border-line bg-white p-2 shadow-window lg:mt-9"
        >
          <div className="px-3 pt-3 pb-1 sm:px-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-[1.15rem] font-semibold text-ink sm:text-[1.25rem]">{t('home.q.who')}</h2>
              <FluidTabs
                label={t('home.q.who')}
                value={props.who}
                onChange={(id) => props.onWho(id as Who)}
                className="w-full sm:w-auto"
                tabs={[
                  { id: 'personal', label: t('home.who.personal'), icon: <UserRound className="size-4" /> },
                  { id: 'business', label: t('home.who.business'), icon: <Briefcase className="size-4" /> },
                ]}
              />
            </div>
            <p className="mt-2 text-[0.92rem] text-quiet">{t(props.who === 'personal' ? 'home.who.personal.hint' : 'home.who.business.hint')}</p>
            {props.who === 'personal' ? (
              <ul className="mt-4 flex min-h-[2.5rem] flex-wrap content-start gap-2" aria-label={t('home.salary.label')}>
                {SALARIES.map((value) => (
                  <li key={value}>
                    <button type="button" aria-pressed={salaryValue === value} onClick={() => props.onSalary(number(value))} className={chip(salaryValue === value)}>
                      <span className={cn('grid size-7 place-items-center rounded-full transition-colors', salaryValue === value ? 'bg-brand text-on-brand' : 'bg-white text-quiet')}>
                        {salaryValue === value ? <Check className="size-4" aria-hidden="true" /> : <Wallet className="size-4" aria-hidden="true" />}
                      </span>
                      <span className="figure">{number(value)}</span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <ul className="mt-4 flex min-h-[2.5rem] flex-wrap content-start gap-2" aria-label={t('home.q.biz')}>
                {BIZ.map((item) => {
                  const active = props.biz === item.id
                  return (
                    <li key={item.id}>
                      <button
                        type="button"
                        aria-pressed={active}
                        onClick={() => props.onBiz(item.id)}
                        className={cn(chip(active), item.id === 'none' && !active && 'border-dashed border-ink/25 bg-white')}
                      >
                        <span className={cn('grid size-7 place-items-center rounded-full transition-colors', active ? 'bg-brand text-on-brand' : 'bg-white text-quiet')}>
                          {active ? <Check className="size-4" aria-hidden="true" /> : item.icon}
                        </span>
                        {t(item.id === 'none' ? 'home.biz.none' : `home.regime.${item.id}`)}
                      </button>
                    </li>
                  )
                })}
              </ul>
            )}
          </div>

          <div className="mt-2 flex flex-col gap-2 rounded-[1.2rem] bg-cloud p-2 sm:flex-row sm:items-center">
            {props.who === 'personal' ? (
              <label className="flex h-12 min-h-12 min-w-0 flex-1 items-center gap-2 rounded-[0.95rem] bg-white px-3.5 ring-1 ring-line focus-within:ring-2 focus-within:ring-brand">
                <span className="hidden shrink-0 text-[0.8rem] font-semibold text-quiet sm:inline">{t('home.l.salary')}</span>
                <Wallet className="size-4.5 shrink-0 text-quiet sm:hidden" aria-hidden="true" />
                <input
                  inputMode="numeric"
                  value={props.salary}
                  aria-label={t('home.salary.label')}
                  onChange={(event) => {
                    const digits = event.target.value.replace(/\D/g, '').slice(0, 11)
                    props.onSalary(digits ? number(Number(digits)) : '')
                  }}
                  placeholder="6 000 000"
                  className="figure h-full min-w-0 flex-1 bg-transparent text-[1rem] font-semibold text-ink outline-none placeholder:font-normal placeholder:text-quiet/70"
                />
                <span className="shrink-0 text-[0.86rem] text-quiet">{t('home.salary.unit')}</span>
              </label>
            ) : (
              <p className="flex h-12 min-w-0 flex-1 items-center rounded-[0.95rem] bg-white px-3.5 text-[0.92rem] text-quiet ring-1 ring-line">
                <span className="truncate">{props.biz ? t(props.biz === 'none' ? 'home.biz.none.hint' : `home.biz.${props.biz}`) : t('home.l.biz.pick')}</span>
              </p>
            )}
            <button
              type="submit"
              disabled={!ready}
              className="group inline-flex h-12 min-w-0 shrink-0 items-center justify-center gap-2 rounded-full bg-brand pr-2 pl-5 text-[1rem] font-semibold whitespace-nowrap text-on-brand shadow-cta transition-[background-color,transform,opacity] hover:bg-brand-hover active:scale-[0.98] disabled:opacity-50"
            >
              {t('home.next')}
              <span className="grid size-8 place-items-center rounded-full bg-ink text-white transition-transform group-hover:translate-x-0.5">
                <ArrowRight className="size-4" aria-hidden="true" />
              </span>
            </button>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-1">
          <p className="text-[0.88rem] text-quiet">{t('home.l.free')}</p>
          <button
            type="button"
            onClick={props.onExample}
            disabled={props.exampleBusy}
            className="group inline-flex items-center gap-2.5 rounded-full text-[0.92rem] font-semibold text-ink disabled:cursor-progress"
          >
            <span className="grid size-8 place-items-center rounded-full bg-ink text-white transition-transform group-hover:scale-105">
              <Play className="size-3.5 fill-current" aria-hidden="true" />
            </span>
            <span>
              {props.exampleBusy ? t('start.example.opening') : t('start.example')}
              <span className="font-normal text-quiet"> · {t('home.l.example.who')}</span>
            </span>
          </button>
        </div>
        {props.failed && (
          <p role="alert" className="mt-3 text-[0.9rem] font-medium text-loss">
            {t('home.failed')}
          </p>
        )}
      </div>

      <div className="relative hidden lg:block" aria-hidden="true">
        <div className="sticky top-24 flex flex-col items-center pt-40">
          <div className="pointer-events-none absolute top-44 size-72 rounded-full bg-[radial-gradient(circle,color-mix(in_srgb,var(--brand-bright)_22%,transparent),transparent_65%)]" />
          <Bubble line={props.line} tail="bottom" className="relative mb-3 -ml-10 w-[16.5rem]" />
          <Mizon mood={props.mood} size={248} look="follow" className="relative" />
        </div>
      </div>
    </section>
  )
}

export function SectionHead({ kicker, title, lead }: { kicker: string; title: string; lead?: string }) {
  return (
    <div className="max-w-[44rem]">
      <p className="text-[0.8rem] font-semibold tracking-[0.08em] text-violet-ink uppercase">{kicker}</p>
      <h2 className="mt-2 text-[clamp(1.7rem,3.4vw,2.6rem)] leading-[1.06] font-semibold text-ink">{title}</h2>
      {lead && <p className="mt-3 text-[1.02rem] leading-relaxed text-quiet">{lead}</p>}
    </div>
  )
}

// ---------------------------------------------------------------- the canvas of the review at work

type Phase = 0 | 1 | 2 | 3 | 4
const STEP_MS = 3200
const PHASES: { mood: MizonMood; log: string }[] = [
  { mood: 'read', log: 'home.l.log.read' },
  { mood: 'search', log: 'home.l.log.banks' },
  { mood: 'count', log: 'home.l.log.count' },
  { mood: 'write', log: 'home.l.log.propose' },
  { mood: 'celebrate', log: 'home.l.log.done' },
]

type Box = { x: number; y: number; w: number; h: number }
interface Layout {
  w: number
  h: number
  statement: Box
  web: Box
  calc: Box
  card: Box
  mizon: { x: number; y: number; size: number; bubble: boolean }
  cursors: Record<Exclude<CursorRole, 'writer'>, [number, number][]>
}

const WIDE: Layout = {
  w: 1120,
  h: 560,
  statement: { x: 32, y: 32, w: 440, h: 498 },
  web: { x: 504, y: 32, w: 360, h: 236 },
  calc: { x: 896, y: 32, w: 192, h: 262 },
  card: { x: 504, y: 300, w: 300, h: 230 },
  mizon: { x: 860, y: 372, size: 150, bubble: true },
  cursors: {
    analyst: [
      [300, 210],
      [380, 470],
      [990, 220],
      [960, 260],
      [990, 270],
    ],
    scout: [
      [700, 500],
      [700, 150],
      [760, 210],
      [640, 240],
      [620, 230],
    ],
    tax: [
      [420, 480],
      [440, 470],
      [930, 150],
      [700, 430],
      [720, 480],
    ],
  },
}

const NARROW: Layout = {
  w: 360,
  h: 560,
  statement: { x: 12, y: 12, w: 336, h: 210 },
  web: { x: 12, y: 236, w: 200, h: 150 },
  calc: { x: 224, y: 236, w: 124, h: 150 },
  card: { x: 12, y: 398, w: 200, h: 150 },
  mizon: { x: 222, y: 404, size: 128, bubble: false },
  cursors: {
    analyst: [
      [200, 120],
      [260, 190],
      [300, 330],
      [280, 350],
      [300, 300],
    ],
    scout: [
      [230, 520],
      [120, 320],
      [150, 330],
      [100, 300],
      [90, 290],
    ],
    tax: [
      [180, 560],
      [200, 560],
      [260, 280],
      [110, 480],
      [150, 520],
    ],
  },
}

function still(): boolean {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false
}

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

function Win({ box, title, icon, live, done, dark, children }: { box: Box; title: ReactNode; icon: ReactNode; live: boolean; done: boolean; dark?: boolean; children: ReactNode }) {
  return (
    <div
      className={cn(
        'absolute flex flex-col overflow-hidden rounded-[14px] border shadow-window transition-[box-shadow,border-color] duration-500',
        dark ? 'border-ink-soft bg-ink text-white' : 'border-line bg-white',
        live && 'border-violet/60 shadow-[0_0_0_4px_rgb(124_92_255/0.12),0_24px_48px_-24px_rgb(13_27_42/0.35)]',
      )}
      style={{ left: box.x, top: box.y, width: box.w, height: box.h }}
    >
      <div className={cn('flex h-8 shrink-0 items-center gap-2 border-b px-3 text-[11.5px] font-semibold', dark ? 'border-white/10 text-white/80' : 'border-line bg-cloud text-ink')}>
        <span className={cn('shrink-0', dark ? 'text-brand' : 'text-quiet')}>{icon}</span>
        <span className="min-w-0 flex-1 truncate">{title}</span>
        <span className={cn('size-2 shrink-0 rounded-full transition-colors', live ? 'animate-pulse bg-violet' : done ? 'bg-profit' : dark ? 'bg-white/20' : 'bg-line')} />
      </div>
      <div className="relative min-h-0 flex-1">{children}</div>
    </div>
  )
}

// The worked example's statement lines: the merchant, the sum and the category it is sorted into.
const LINES: { who: string; amount: number; cat: string; color: string }[] = [
  { who: 'Korzinka', amount: -328_700, cat: 'home.l.cat.groceries', color: '#16a34a' },
  { who: 'Yandex Go', amount: -40_600, cat: 'home.l.cat.transport', color: '#1463ff' },
  { who: 'Netflix', amount: -129_000, cat: 'home.l.cat.subscriptions', color: '#7c5cff' },
  { who: 'Express24', amount: -155_200, cat: 'home.l.cat.delivery', color: '#f59e0b' },
  { who: 'Orient Soft', amount: 14_500_000, cat: 'home.l.cat.salary', color: '#0f9d58' },
  { who: 'Havas', amount: -314_000, cat: 'home.l.cat.groceries', color: '#16a34a' },
  { who: 'Spotify', amount: -44_900, cat: 'home.l.cat.subscriptions', color: '#7c5cff' },
  { who: 'Beeline', amount: -70_000, cat: 'home.l.cat.mobile', color: '#0ea5e9' },
  { who: 'Uzonline', amount: -149_000, cat: 'home.l.cat.mobile', color: '#0ea5e9' },
]

function StatementBody({ on, done, compactView }: { on: boolean; done: boolean; compactView: boolean }) {
  const { t } = useTranslation()
  const rows = compactView ? LINES.slice(0, 4) : LINES
  return (
    <div className="absolute inset-0 flex flex-col">
      <div className="flex items-center gap-2 border-b border-line px-3 py-2 text-[10.5px] text-quiet">
        <span>{t('home.l.win.sorted')}</span>
        <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-cloud">
          <span className="block h-full rounded-full bg-brand transition-[width] ease-out" style={{ width: on || done ? '100%' : '6%', transitionDuration: on ? '2600ms' : '0ms' }} />
        </span>
      </div>
      <ul className="min-h-0 flex-1 divide-y divide-line/70 overflow-hidden">
        {rows.map((line, i) => (
          <li key={i} className="flex items-center gap-2.5 px-3 py-[7px]">
            <MerchantLogo
              name={line.who}
              size={26}
              fallback={<span className="grid size-[26px] shrink-0 place-items-center rounded-[30%] bg-cloud text-[10px] font-semibold text-quiet">{line.who.slice(0, 1)}</span>}
            />
            <span className="w-full min-w-0 flex-1">
              <span className="block truncate text-[11.5px] font-medium text-ink">{line.who}</span>
              <span className="mt-0.5 flex h-3.5 items-center">
                <motion.span
                  initial={false}
                  animate={{ opacity: on || done ? 1 : 0, x: on || done ? 0 : -4 }}
                  transition={{ duration: 0.25, delay: on ? 0.2 + i * 0.26 : 0 }}
                  className="inline-flex items-center gap-1 rounded-full px-1.5 text-[9.5px] font-semibold"
                  style={{ background: `${line.color}1a`, color: line.color }}
                >
                  <span className="size-1.5 rounded-full" style={{ background: line.color }} />
                  {t(line.cat)}
                </motion.span>
                {!(on || done) && <span className="h-1.5 w-12 rounded-full bg-line" />}
              </span>
            </span>
            <span className={cn('figure shrink-0 text-[11.5px] font-semibold', line.amount > 0 ? 'text-profit' : 'text-ink')}>
              {line.amount > 0 ? '+' : '−'}
              {number(Math.abs(line.amount))}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function WebBody({ on, done, compactView }: { on: boolean; done: boolean; compactView: boolean }) {
  const { t } = useTranslation()
  const banks = [
    ['Kapitalbank', '22%'],
    ['Hamkorbank', '21%'],
    ['Ipak Yo‘li', '20.5%'],
  ]
  return (
    <div className="absolute inset-0 flex flex-col">
      <div className="mx-2.5 mt-2.5 flex h-6 items-center gap-1.5 rounded-md bg-cloud px-2 text-[10.5px] text-quiet ring-1 ring-line">
        <Lock className="size-3 shrink-0 text-profit" aria-hidden="true" />
        <span className="mono truncate">
          bank.uz/<span className="text-ink">{compactView ? 'deposits' : 'deposits/sum?term=12'}</span>
        </span>
      </div>
      <div className="flex-1 space-y-1.5 px-3 pt-3">
        <div className="h-2.5 w-1/2 rounded-full bg-ink/80" />
        <p className="pt-1 text-[10px] text-quiet">{t('home.l.win.deposits')}</p>
        {banks.slice(0, compactView ? 2 : 3).map(([bank, rate], i) => (
          <div
            key={bank}
            className={cn('flex items-center justify-between gap-2 rounded-md px-1.5 py-1 transition-colors duration-500', (on || done) && i === 0 && 'bg-violet-wash')}
            style={{ transitionDelay: on ? `${500 + i * 450}ms` : '0ms' }}
          >
            <span className="truncate text-[10.5px] font-medium text-ink">{bank}</span>
            <span className={cn('mono shrink-0 text-[10.5px] font-semibold transition-colors duration-500', on || done ? 'text-violet-ink' : 'text-line')} style={{ transitionDelay: on ? `${700 + i * 450}ms` : '0ms' }}>
              {rate}
            </span>
          </div>
        ))}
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
  const spent = useCountUp(8_923_100, on)
  const idle = useCountUp(6_400_000, on, 1900)
  const year = useCountUp(1_408_000, on, 2300)
  const visible = on || done
  return (
    <div className="absolute inset-0 flex flex-col justify-between p-3">
      <div className="space-y-2">
        {[
          ['home.l.win.spent', spent],
          ['home.l.win.idle', idle],
        ].map(([key, value]) => (
          <div key={key as string} className={cn('transition-opacity duration-300', visible ? 'opacity-100' : 'opacity-30')}>
            <p className="text-[10px] text-white/55">{t(key as string)}</p>
            <p className="mono text-[12px] leading-tight text-white/85">{visible ? compact(value as number, lang) : '—'}</p>
          </div>
        ))}
      </div>
      <div className="rounded-lg bg-white/[0.06] p-2 ring-1 ring-white/10">
        <p className="text-[10px] text-white/60">{t('home.l.win.year')}</p>
        <p className={cn('figure leading-none font-semibold text-brand', compactView ? 'text-[15px]' : 'text-[22px]')}>{visible ? `+${compact(year, lang)}` : '—'}</p>
      </div>
    </div>
  )
}

function CardBody({ on, done }: { on: boolean; done: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  return (
    <div className="absolute inset-0 flex flex-col p-3.5">
      <span className="grid size-8 place-items-center rounded-[30%] bg-[linear-gradient(140deg,var(--brand),var(--brand-bright))] text-on-brand">
        <PiggyBank className="size-4" aria-hidden="true" />
      </span>
      <div className="mt-2.5 space-y-1.5">
        {[0.95, 0.7].map((w, i) => (
          <div key={i} className="h-1.5 rounded-full bg-line">
            <div
              className="h-full rounded-full bg-ink/70 transition-[width] ease-out"
              style={{ width: on || done ? `${w * 100}%` : '0%', transitionDuration: on ? '500ms' : '0ms', transitionDelay: on ? `${200 + i * 380}ms` : '0ms' }}
            />
          </div>
        ))}
      </div>
      <p className={cn('mt-2.5 w-fit rounded-full bg-brand-wash px-2 py-0.5 text-[10.5px] font-semibold text-brand-ink transition-opacity duration-500', on || done ? 'opacity-100' : 'opacity-0')} style={{ transitionDelay: on ? '1200ms' : '0ms' }}>
        +{money(117_000, lang)} {t('home.l.win.month')}
      </p>
      <div className="mt-auto h-7 overflow-hidden rounded-full bg-ink/90">
        <div className="flex h-full items-center overflow-hidden bg-brand pl-3 text-[10.5px] font-semibold text-on-brand transition-[width] ease-linear" style={{ width: on ? '100%' : done ? '100%' : '0%', transitionDuration: on ? '2400ms' : '0ms', transitionDelay: on ? '1400ms' : '0ms' }}>
          <span className="whitespace-nowrap">{t('home.l.win.hold')}</span>
        </div>
      </div>
      <motion.div
        initial={false}
        animate={{ opacity: done ? 1 : 0, scale: done ? 1 : 0.8, y: done ? 0 : 6 }}
        transition={{ type: 'spring', stiffness: 380, damping: 22 }}
        className="absolute top-3 right-3 inline-flex items-center gap-1.5 rounded-full bg-profit px-2.5 py-1 text-[11px] font-semibold text-white shadow-card"
      >
        <Check className="size-3.5" aria-hidden="true" />
        {t('home.l.win.done')}
      </motion.div>
    </div>
  )
}

export function MoneyCanvas() {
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
        aria-label={t('home.l.canvas.label')}
        className="dotgrid relative overflow-hidden rounded-[1.75rem] border border-line bg-cloud"
        style={{ height: width ? layout.h * scale : undefined, aspectRatio: width ? undefined : '2 / 1' }}
      >
        {width > 0 && (
          <div className="absolute top-0 left-0 origin-top-left" style={{ width: layout.w, height: layout.h, transform: `scale(${scale})` }}>
            <Win box={layout.statement} title={t('home.l.win.statement')} icon={<FileText className="size-3.5" />} live={phase === 0} done={phase > 0}>
              <StatementBody on={phase === 0} done={phase > 0} compactView={narrow} />
            </Win>
            <Win box={layout.web} title={<span className="mono font-medium">bank.uz</span>} icon={<Globe className="size-3.5" />} live={phase === 1} done={phase > 1}>
              <WebBody on={phase === 1} done={phase > 1} compactView={narrow} />
            </Win>
            <Win box={layout.calc} title={t('home.l.win.sums')} icon={<Sigma className="size-3.5" />} live={phase === 2} done={phase > 2} dark>
              <CalcBody on={phase === 2} done={phase > 2} compactView={narrow} />
            </Win>
            <Win box={layout.card} title={t('home.l.win.suggestion')} icon={<Sparkles className="size-3.5" />} live={phase === 3} done={phase > 3}>
              <CardBody on={phase === 3} done={phase > 3} />
            </Win>
            <div className="absolute" style={{ left: layout.mizon.x, top: layout.mizon.y }}>
              {layout.mizon.bubble && (
                <MizonSays tail="bottom" className="absolute bottom-[calc(100%-0.25rem)] left-2 w-60 text-[13px]">
                  {t(log)}
                </MizonSays>
              )}
              <Mizon mood={mood} size={layout.mizon.size} />
            </div>
            <AgentCursor role="analyst" label="Mizon · Analyst" x={layout.cursors.analyst[phase][0]} y={layout.cursors.analyst[phase][1]} />
            <AgentCursor role="scout" label="Mizon · Scout" x={layout.cursors.scout[phase][0]} y={layout.cursors.scout[phase][1]} />
            <AgentCursor role="tax" label="Mizon · Tax" x={layout.cursors.tax[phase][0]} y={layout.cursors.tax[phase][1]} />
          </div>
        )}
      </div>
      <div className="mt-3 flex items-center gap-3 px-1" aria-hidden="true">
        <ol className="flex gap-1">
          {PHASES.map((_, i) => (
            <li key={i} className={cn('h-1.5 rounded-full transition-all duration-500', i === phase ? 'w-6 bg-violet' : i < phase ? 'w-1.5 bg-ink/40' : 'w-1.5 bg-ink/15')} />
          ))}
        </ol>
        <p className="mono min-w-0 truncate text-[0.82rem] text-quiet">
          <span className="text-violet-ink">●</span> {t(log)}
        </p>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- the bento

const card = cn(
  'group relative flex flex-col overflow-hidden rounded-[1.4rem] bg-white p-5 sm:p-6',
  'shadow-[inset_0_0_0_1px_rgb(13_27_42/0.07),0_1px_2px_-1px_rgb(13_27_42/0.08),0_2px_4px_0_rgb(13_27_42/0.04),0_24px_40px_-28px_rgb(13_27_42/0.25)]',
)

function Head({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return (
    <div className="relative z-10">
      <h3 className="flex items-center gap-2 text-[1.2rem] font-semibold text-ink sm:text-[1.3rem]">
        <span className="grid size-8 place-items-center rounded-xl bg-brand-wash text-brand-ink">{icon}</span>
        {title}
      </h3>
      <p className="mt-2 max-w-[46ch] text-[0.95rem] leading-relaxed text-quiet">{text}</p>
    </div>
  )
}

const MONTH_PARTS = [
  { key: 'home.l.cat.groceries', share: 0.27, color: '#16a34a' },
  { key: 'home.l.cat.loans', share: 0.15, color: '#334155' },
  { key: 'home.l.cat.delivery', share: 0.12, color: '#f59e0b' },
  { key: 'home.l.cat.subscriptions', share: 0.06, color: '#7c5cff' },
]

export function MoneyBento({ onExample, exampleBusy }: { onExample: () => void; exampleBusy: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const [hot, setHot] = useState<string | null>(null)
  const hover = (id: string) => ({ onPointerEnter: () => setHot(id), onPointerLeave: () => setHot(null) })
  const left = compactParts(10_076_900, lang)
  const year = compactParts(1_408_000, lang)
  const regimes = [
    { key: 'home.regime.self_employed', total: 0.42, cheapest: true },
    { key: 'home.regime.yatt', total: 0.66, cheapest: false },
    { key: 'home.regime.llc', total: 1, cheapest: false },
  ]

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      {/* The month against the salary, two columns wide. */}
      <div className={cn(card, 'min-h-[22rem] md:col-span-2')} {...hover('month')}>
        <div className="pointer-events-none relative -mx-6 -mt-6 mb-5 grid h-52 place-items-center border-b border-line bg-cloud px-6 sm:h-56">
          <motion.div
            className="hero-blue w-full max-w-[26rem] rounded-[1.4rem] p-4 text-white shadow-[0_24px_40px_-24px_color-mix(in_srgb,var(--brand-strong)_70%,transparent)]"
            initial={false}
            animate={{ y: hot === 'month' ? -4 : 0, rotate: hot === 'month' ? -0.6 : 0 }}
            transition={{ type: 'spring', stiffness: 260, damping: 20 }}
          >
            <p className="text-[0.72rem] text-white/75">{t('home.l.left')}</p>
            <p className="figure mt-0.5 text-[1.9rem] leading-none font-semibold">
              {left.text}
              <span className="ml-1.5 text-[0.85rem] font-medium text-white/80">{left.unit}</span>
            </p>
            <div className="mt-3 flex h-2 gap-[3px] overflow-hidden rounded-full">
              {[...MONTH_PARTS, { key: 'left', share: 0.4, color: 'rgb(255 255 255 / 0.25)' }].map((part) => (
                <motion.span key={part.key} className="h-full rounded-full" style={{ background: part.color }} initial={false} animate={{ flexGrow: hot === 'month' && part.key !== 'left' ? part.share * 1.15 : part.share }} />
              ))}
            </div>
            <div className="mt-3 flex flex-wrap gap-x-3 gap-y-1 text-[0.72rem] text-white/80">
              {MONTH_PARTS.map((part) => (
                <span key={part.key} className="inline-flex items-center gap-1.5">
                  <span className="size-1.5 rounded-full" style={{ background: part.color }} />
                  {t(part.key)}
                </span>
              ))}
            </div>
          </motion.div>
        </div>
        <Head icon={<Wallet className="size-4.5" />} title={t('home.l.b.month.t')} text={t('home.l.b.month.d')} />
      </div>

      {/* What the suggestions are worth. */}
      <div className={cn(card, 'min-h-[22rem]')} {...hover('worth')}>
        <p className="text-[0.72rem] font-semibold tracking-[0.08em] text-quiet uppercase">{t('home.l.b.worth.unit')}</p>
        <p className="figure mt-1 text-[2.6rem] leading-none font-semibold text-ink">
          +{year.text}
          <span className="ml-1.5 text-[1rem] font-medium tracking-normal text-quiet">{year.unit}</span>
        </p>
        <div className="mt-5 flex h-28 items-end gap-3">
          {[
            { key: 'home.l.b.worth.deposit', h: 1 },
            { key: 'home.l.b.worth.subs', h: 0.55 },
            { key: 'home.l.b.worth.cashback', h: 0.32 },
          ].map((bar, i) => (
            <div key={bar.key} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
              <motion.div
                className={cn('w-full rounded-t-lg', i === 0 ? 'bg-brand' : 'bg-brand/45')}
                initial={false}
                animate={{ height: `${(hot === 'worth' ? Math.min(1, bar.h * 1.06) : bar.h) * 100}%` }}
                transition={{ type: 'spring', stiffness: 200, damping: 20 }}
              />
              <span className="truncate text-[0.74rem] text-quiet">{t(bar.key)}</span>
            </div>
          ))}
        </div>
        <div className="mt-auto pt-5">
          <Head icon={<TrendingUp className="size-4.5" />} title={t('home.l.b.worth.t')} text={t('home.l.b.worth.d')} />
        </div>
      </div>

      {/* Taxes. */}
      <div className={card}>
        <Head icon={<Calculator className="size-4.5" />} title={t('home.l.b.tax.t')} text={t('home.l.b.tax.d')} />
        <ul className="mt-5 space-y-3">
          {regimes.map((row) => (
            <li key={row.key}>
              <div className="flex items-baseline justify-between gap-2 text-[0.84rem]">
                <span className="truncate text-ink">{t(row.key)}</span>
                {row.cheapest && (
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-profit-wash px-2 py-0.5 text-[0.72rem] font-semibold text-profit">
                    <Check className="size-3" aria-hidden="true" />
                    {t('home.l.b.tax.cheapest')}
                  </span>
                )}
              </div>
              <div className="mt-1.5 flex gap-[3px]">
                {Array.from({ length: 14 }, (_, i) => (
                  <span key={i} className={cn('h-1.5 flex-1 rounded-full', i < Math.round(row.total * 14) ? (row.cheapest ? 'bg-brand' : 'bg-ink/25') : 'bg-line/70')} />
                ))}
              </div>
            </li>
          ))}
        </ul>
      </div>

      {/* The voice accountant. */}
      <div className={card} {...hover('voice')}>
        <Head icon={<Mic className="size-4.5" />} title={t('home.l.b.voice.t')} text={t('home.l.b.voice.d')} />
        <div className="mt-5 space-y-2.5">
          <div className="ml-auto w-fit max-w-[90%] rounded-[1rem] rounded-br-md bg-ink px-3.5 py-2 text-[0.86rem] text-white">{t('home.l.b.voice.said')}</div>
          <motion.div
            className="flex items-center gap-3 rounded-[1rem] border border-line bg-cloud px-3 py-2.5"
            initial={false}
            animate={{ y: hot === 'voice' ? -2 : 0 }}
          >
            <span className="grid size-8 shrink-0 place-items-center rounded-[30%] bg-profit-wash text-profit">
              <Store className="size-4" aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[0.86rem] font-medium text-ink">{t('home.l.b.voice.entry')}</span>
              <span className="block text-[0.74rem] text-quiet">{t('home.l.b.voice.when')}</span>
            </span>
            <span className="figure shrink-0 text-[0.88rem] font-semibold text-profit">+{number(450_000)}</span>
          </motion.div>
        </div>
      </div>

      {/* Sources. */}
      <div className={card}>
        <Head icon={<BookOpenCheck className="size-4.5" />} title={t('home.l.b.src.t')} text={t('home.l.b.src.d')} />
        <ul className="mt-5 space-y-2">
          {[
            ['cbu.uz', 'home.l.b.src.cbu'],
            ['soliq.uz', 'home.l.b.src.soliq'],
            ['lex.uz', 'home.l.b.src.lex'],
            ['bank.uz', 'home.l.b.src.banks'],
          ].map(([site, key]) => (
            <li key={site} className="flex items-center justify-between gap-2 border-b border-dashed border-line pb-2 last:border-0">
              <span className="mono truncate text-[0.82rem] text-ink">{site}</span>
              <span className="shrink-0 text-[0.78rem] text-quiet">{t(key)}</span>
            </li>
          ))}
        </ul>
      </div>

      {/* Approve, receipt, undo: full width, with cursors at work. */}
      <div className={cn(card, 'gap-6 p-0! md:col-span-3 md:flex-row')} {...hover('approve')}>
        <div className="flex flex-1 flex-col items-start justify-center gap-4 p-6 md:p-8">
          <Head icon={<ShieldCheck className="size-4.5" />} title={t('home.l.b.yes.t')} text={t('home.l.b.yes.d')} />
          <button
            type="button"
            onClick={onExample}
            disabled={exampleBusy}
            className="inline-flex h-11 items-center gap-2 rounded-full bg-ink pr-5 pl-4 text-[0.92rem] font-semibold text-white transition-[background-color,transform] hover:bg-ink-soft active:scale-[0.97] disabled:cursor-progress"
          >
            <Play className="size-3.5 fill-current" aria-hidden="true" />
            {exampleBusy ? t('start.example.opening') : t('start.example')}
          </button>
        </div>
        <div className="relative min-h-[16rem] flex-1 overflow-hidden pt-6 pl-6 md:pt-8">
          <div className="relative h-full min-h-[15rem] rounded-tl-2xl border-t border-l border-line bg-cloud p-5 pt-6">
            <p className="font-heading text-[0.95rem] font-semibold text-ink">{t('home.l.b.yes.doc')}</p>
            <div className="mt-3 max-w-[22rem] space-y-2 rounded-[1rem] border border-line bg-white p-3.5 shadow-card">
              {[
                ['home.l.b.yes.from', 'Uzcard ·· 4417'],
                ['home.l.b.yes.to', 'Kapitalbank · 22%'],
                ['home.l.b.yes.sum', money(6_400_000, lang)],
              ].map(([key, value]) => (
                <div key={key} className="flex items-baseline justify-between gap-3 text-[0.82rem]">
                  <span className="text-quiet">{t(key)}</span>
                  <span className="figure truncate font-semibold text-ink">{value}</span>
                </div>
              ))}
              <div className="flex items-center gap-2 pt-1">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-profit-wash px-2.5 py-1 text-[0.76rem] font-semibold text-profit">
                  <Check className="size-3.5" aria-hidden="true" />
                  {t('home.l.win.done')}
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-cloud px-2.5 py-1 text-[0.76rem] font-semibold text-ink ring-1 ring-line">
                  <Undo2 className="size-3.5" aria-hidden="true" />
                  {t('home.l.b.yes.undo')}
                </span>
              </div>
            </div>
            <motion.div className="absolute top-14 right-[16%]" initial={false} animate={hot === 'approve' ? { x: -30, y: 18 } : { x: 0, y: 0 }} transition={{ duration: 0.7, ease: 'easeOut' }}>
              <AgentCursor role="analyst" label="Mizon · Analyst" />
            </motion.div>
            <motion.div className="absolute right-[30%] bottom-8" initial={false} animate={hot === 'approve' ? { x: 26, y: -14 } : { x: 0, y: 0 }} transition={{ duration: 0.7, ease: 'easeOut' }}>
              <AgentCursor role="tax" label="Mizon · Tax" />
            </motion.div>
          </div>
        </div>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- the last call and the fine print

export function MoneyFooter({ onGo }: { onGo: () => void }) {
  const { t } = useTranslation()
  const [awake, setAwake] = useState(false)
  return (
    <footer className="mx-auto w-full max-w-[76rem] px-4 pb-10 sm:px-8">
      <div className="dotgrid-dark relative overflow-hidden rounded-[1.75rem] bg-ink px-6 py-10 sm:px-10 sm:py-12" onPointerEnter={() => setAwake(true)} onPointerLeave={() => setAwake(false)}>
        <div className="pointer-events-none absolute -right-24 -bottom-32 size-96 rounded-full bg-[radial-gradient(circle,color-mix(in_srgb,var(--brand-bright)_40%,transparent),transparent_65%)]" />
        <div className="relative grid items-center gap-8 md:grid-cols-[minmax(0,1fr)_auto]">
          <div>
            <h2 className="max-w-[20ch] text-[clamp(1.8rem,3.6vw,2.8rem)] leading-[1.05] font-semibold text-white">{t('home.l.footer.title')}</h2>
            <button
              type="button"
              onClick={onGo}
              onFocus={() => setAwake(true)}
              onBlur={() => setAwake(false)}
              className="group mt-7 inline-flex h-12 items-center gap-2 rounded-full bg-brand pr-2 pl-5 font-semibold text-on-brand shadow-cta transition-colors hover:bg-brand-hover"
            >
              {t('home.l.footer.go')}
              <span className="grid size-8 place-items-center rounded-full bg-ink text-white transition-transform group-hover:translate-x-0.5">
                <ArrowRight className="size-4" aria-hidden="true" />
              </span>
            </button>
          </div>
          <div className="relative hidden justify-self-end md:block" aria-hidden="true">
            <AnimatePresence>
              {awake && (
                <motion.div
                  className="absolute right-[85%] bottom-[60%] w-max max-w-[13rem]"
                  initial={{ opacity: 0, y: 8, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 6, scale: 0.95 }}
                  transition={{ duration: 0.2 }}
                >
                  <MizonSays tail="right" className="text-[0.92rem]">
                    {t('start.footer.awake')}
                  </MizonSays>
                </motion.div>
              )}
            </AnimatePresence>
            <Mizon mood={awake ? 'happy' : 'sleep'} size={170} look={awake ? 'left' : 'center'} />
          </div>
        </div>
      </div>
      <div className="mt-6 flex flex-col gap-4 px-1 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <Logo />
          <p className="text-[0.85rem] text-quiet">{t('home.l.footer.made')}</p>
        </div>
        <LanguageSwitch size="sm" />
      </div>
      <p className="mt-4 px-1 text-[0.8rem] text-quiet">{t('home.foot')}</p>
    </footer>
  )
}

