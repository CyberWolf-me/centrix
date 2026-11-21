// Small pieces the redesigned screens share: a colour and an icon per category, a monogram for
// a merchant, the voice orb, bars of daily spending, a segmented bar and a trend chip.

import {
  ArrowDownLeft,
  ArrowLeftRight,
  ArrowUpRight,
  BellRing,
  CreditCard,
  FileText,
  PiggyBank,
  Scissors,
  Sparkles,
  Vault,
  Banknote,
  Bike,
  Building2,
  CalendarClock,
  CarTaxiFront,
  CircleHelp,
  Coffee,
  Coins,
  GraduationCap,
  HandCoins,
  HeartPulse,
  House,
  KeyRound,
  Landmark,
  Megaphone,
  Package,
  PlugZap,
  Receipt,
  Repeat,
  Scale,
  Shirt,
  ShoppingBasket,
  Store,
  Ticket,
  TrendingDown,
  TrendingUp,
  Undo2,
  Users,
  UsersRound,
  Wifi,
  Wrench,
  type LucideIcon,
} from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { WithLogo } from '@/components/brand/merchant'
import { brandIn } from '@/lib/brands'
import { compactParts, money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { ActionType, Proposal } from '@/lib/money'
import { cn } from '@/lib/utils'
import { Impact } from './parts'

export interface Look {
  Icon: LucideIcon
  /** The category's colour, for icons, bars and dots. */
  color: string
  /** A pale wash of it, behind the icon. */
  wash: string
}

const L = (Icon: LucideIcon, color: string, wash: string): Look => ({ Icon, color, wash })

/** Every category of rules/categories.yaml, with its own colour. */
export const LOOKS: Record<string, Look> = {
  salary: L(Banknote, '#0f9d58', '#e3f6ec'),
  rent_income: L(KeyRound, '#0f9d58', '#e3f6ec'),
  other_income: L(Coins, '#0f9d58', '#e3f6ec'),
  transfer_in: L(ArrowDownLeft, '#0f9d58', '#e3f6ec'),
  refund: L(Undo2, '#0e9f9a', '#dff5f3'),
  own_transfer: L(ArrowLeftRight, '#64748b', '#eef1f5'),
  groceries: L(ShoppingBasket, '#16a34a', '#e4f6e9'),
  cafes: L(Coffee, '#f97316', '#fff0e5'),
  delivery: L(Bike, '#f59e0b', '#fff6e0'),
  transport: L(CarTaxiFront, '#1463ff', '#e8f0ff'),
  subscriptions: L(Repeat, '#7c5cff', '#efebff'),
  mobile_internet: L(Wifi, '#0ea5e9', '#e2f4fd'),
  utilities: L(PlugZap, '#eab308', '#fdf7dc'),
  housing: L(House, '#4f46e5', '#ebeafe'),
  health: L(HeartPulse, '#e11d48', '#fde7ec'),
  education: L(GraduationCap, '#0d9488', '#e0f4f2'),
  clothes: L(Shirt, '#db2777', '#fce7f3'),
  entertainment: L(Ticket, '#9333ea', '#f3e8ff'),
  family: L(Users, '#ef6c4d', '#fdece7'),
  instalments: L(CalendarClock, '#475569', '#edf0f4'),
  loans: L(Landmark, '#334155', '#e9edf2'),
  cash_out: L(HandCoins, '#65a30d', '#eef6e0'),
  fees: L(Receipt, '#64748b', '#eef1f5'),
  other: L(CircleHelp, '#94a3b8', '#f1f4f8'),
  sales: L(Store, '#0f9d58', '#e3f6ec'),
  supplies: L(Package, '#b45309', '#fbf0e2'),
  wages: L(UsersRound, '#4f46e5', '#ebeafe'),
  rent_paid: L(Building2, '#334155', '#e9edf2'),
  taxes: L(Scale, '#c2185b', '#fde8ef'),
  equipment: L(Wrench, '#0369a1', '#e0f0fa'),
  marketing: L(Megaphone, '#ea580c', '#ffeee3'),
}

export function lookOf(category: string): Look {
  return LOOKS[category] ?? LOOKS.other
}

/** A category's icon on its own pale colour. */
export function CategoryBadge({ category, size = 40, className }: { category: string; size?: number; className?: string }) {
  const look = lookOf(category)
  return (
    <span
      aria-hidden="true"
      className={cn('grid shrink-0 place-items-center rounded-[30%]', className)}
      style={{ width: size, height: size, background: look.wash, color: look.color }}
    >
      <look.Icon style={{ width: size * 0.48, height: size * 0.48 }} strokeWidth={2} />
    </span>
  )
}

const MONO = ['#1463ff', '#7c5cff', '#0e9f9a', '#f97316', '#e11d48', '#0f9d58', '#4f46e5', '#db2777']

/** A merchant's or a person's initials in a colour picked from the name. */
export function Monogram({ name, size = 40 }: { name: string; size?: number }) {
  const clean = name.replace(/["«»“”]/g, '').replace(/\b(OOO|ООО|MChJ|AO|АО|ЧП|LLC|YaTT|ИП)\b/gi, '').trim()
  const words = clean.split(/\s+/).filter((word) => /[\p{L}\d]/u.test(word))
  const initials = (words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? '?').slice(0, 2)).toUpperCase()
  let hash = 0
  for (const char of clean) hash = (hash * 31 + char.charCodeAt(0)) >>> 0
  const color = MONO[hash % MONO.length]
  return (
    <span
      aria-hidden="true"
      className="grid shrink-0 place-items-center rounded-full text-[0.8rem] font-semibold tracking-tight text-white"
      style={{ width: size, height: size, background: `linear-gradient(140deg, ${color}, ${color}cc)` }}
    >
      {initials}
    </span>
  )
}

/** The voice: a soft, slowly turning orb. Brighter and pulsing while it listens. */
export function Orb({ size = 64, active = false, level = 0, className }: { size?: number; active?: boolean; level?: number; className?: string }) {
  const still = useReducedMotion()
  return (
    <span aria-hidden="true" className={cn('orb relative inline-block shrink-0 rounded-full', active && 'orb-active', className)} style={{ width: size, height: size }}>
      <motion.span
        className="orb-core absolute inset-0 rounded-full"
        animate={still ? undefined : { scale: active ? 1 + Math.min(1, level * 4) * 0.12 : [1, 1.04, 1] }}
        transition={active ? { duration: 0.08 } : { duration: 3.2, repeat: Infinity, ease: 'easeInOut' }}
      />
      <span className="orb-shine absolute inset-[12%] rounded-full" />
    </span>
  )
}

/** Each day's spending as a bar; the biggest day and today stand out; a tap shows the sum. */
export function DayBars({ days, height = 120, tone = 'light' }: { days: { day: string; spent: number }[]; height?: number; tone?: 'light' | 'dark' }) {
  const lang = useLang()
  const still = useReducedMotion()
  const top = Math.max(1, ...days.map((d) => d.spent))
  const last = days.length - 1
  const [picked, setPicked] = useState<number>(last)
  const dark = tone === 'dark'
  return (
    <div>
      <div className="flex items-end gap-[3px]" style={{ height }}>
        {days.map((d, index) => {
          const on = index === picked
          return (
            <button
              key={d.day}
              type="button"
              onClick={() => setPicked(index)}
              onPointerEnter={() => setPicked(index)}
              aria-label={`${d.day}: ${money(d.spent, lang)}`}
              className="group relative flex h-full min-w-0 flex-1 items-end"
            >
              <motion.span
                className={cn(
                  'block w-full rounded-[6px]',
                  on ? 'bg-brand' : dark ? 'bg-white/15 group-hover:bg-white/30' : 'bg-brand/15 group-hover:bg-brand/30',
                )}
                initial={{ height: still ? `${Math.max(4, (d.spent / top) * 100)}%` : '4%' }}
                animate={{ height: `${Math.max(4, (d.spent / top) * 100)}%` }}
                transition={{ duration: 0.6, delay: still ? 0 : index * 0.015, ease: [0.2, 0.8, 0.2, 1] }}
              />
            </button>
          )
        })}
      </div>
      {days[picked] && (
        <p className={cn('mt-2 flex items-baseline justify-between text-[0.8rem]', dark ? 'text-white/60' : 'text-quiet')}>
          <span>{Number(days[picked].day.slice(8, 10))}</span>
          <span className={cn('figure font-semibold', dark ? 'text-white' : 'text-ink')}>{money(days[picked].spent, lang)}</span>
        </p>
      )}
    </div>
  )
}

/** Parts of a whole as one bar of colours. */
export function SegmentBar({ parts, className }: { parts: { key: string; share: number; color: string }[]; className?: string }) {
  return (
    <div className={cn('flex h-2.5 w-full gap-[3px] overflow-hidden rounded-full', className)} aria-hidden="true">
      {parts
        .filter((part) => part.share > 0)
        .map((part) => (
          <motion.span
            key={part.key}
            className="h-full rounded-full"
            style={{ background: part.color }}
            initial={{ flexGrow: 0.0001 }}
            animate={{ flexGrow: part.share }}
            transition={{ duration: 0.8, ease: [0.2, 0.8, 0.2, 1] }}
          />
        ))}
    </div>
  )
}

/** "↓ 12% vs last month": green when spending went down. */
export function Trend({ now, before, label, tone = 'light' }: { now: number; before: number | null | undefined; label: string; tone?: 'light' | 'dark' }) {
  if (before === null || before === undefined || before <= 0) return null
  const change = Math.round(((now - before) / before) * 100)
  const down = change <= 0
  const Icon = down ? TrendingDown : TrendingUp
  return (
    <span
      className={cn(
        'figure inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[0.76rem] font-semibold',
        tone === 'dark' ? (down ? 'bg-[#7dffb2]/15 text-[#a6ffcc]' : 'bg-[#ff8fa6]/15 text-[#ffc2cf]') : down ? 'bg-profit-wash text-profit' : 'bg-loss-wash text-loss',
      )}
    >
      <Icon className="size-3.5" aria-hidden="true" />
      {Math.abs(change)}% {label}
    </span>
  )
}

// ---------------------------------------------------------------- Centrix's suggestions as cards

const ACTION_LOOK: Record<ActionType, { Icon: LucideIcon; from: string; to: string }> = {
  open_deposit: { Icon: PiggyBank, from: '#1463ff', to: '#4f8fff' },
  transfer: { Icon: ArrowLeftRight, from: '#1463ff', to: '#22d3ee' },
  cancel_subscription: { Icon: Scissors, from: '#7c5cff', to: '#c084fc' },
  set_sweep: { Icon: Vault, from: '#0e9f9a', to: '#34d399' },
  set_setaside: { Icon: Vault, from: '#c2185b', to: '#f472b6' },
  open_pot: { Icon: PiggyBank, from: '#0e9f9a', to: '#5eead4' },
  order_card: { Icon: CreditCard, from: '#f97316', to: '#fbbf24' },
  prepare_declaration: { Icon: FileText, from: '#c2185b', to: '#fb7185' },
  send_reminder: { Icon: BellRing, from: '#ea580c', to: '#fb923c' },
  loan_application: { Icon: Landmark, from: '#334155', to: '#64748b' },
  schedule_payment: { Icon: CalendarClock, from: '#4f46e5', to: '#818cf8' },
}

export function ActionIcon({ type, size = 44 }: { type: ActionType; size?: number }) {
  const look = ACTION_LOOK[type] ?? { Icon: Sparkles, from: '#1463ff', to: '#7c5cff' }
  return (
    <span
      aria-hidden="true"
      className="grid shrink-0 place-items-center rounded-[30%] text-white shadow-[0_8px_18px_-8px_rgb(13_27_42/0.45)]"
      style={{ width: size, height: size, background: `linear-gradient(140deg, ${look.from}, ${look.to})` }}
    >
      <look.Icon style={{ width: size * 0.46, height: size * 0.46 }} strokeWidth={2} />
    </span>
  )
}

/** One suggestion: its icon, its title and what it is worth; opens the proposal. */
export function InsightCard({ proposal, to, className }: { proposal: Proposal; to: string; className?: string }) {
  return (
    <Link
      to={to}
      className={cn(
        'group flex min-w-0 flex-col gap-3 rounded-[22px] border border-line/80 bg-white p-4 shadow-card transition-all hover:-translate-y-0.5 hover:shadow-lift',
        className,
      )}
    >
      <span className="flex items-start justify-between gap-3">
        <WithLogo name={brandIn(proposal)}>
          <ActionIcon type={proposal.action.type} />
        </WithLogo>
        <ArrowUpRight className="size-4.5 shrink-0 text-quiet transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
      </span>
      <span className="line-clamp-2 text-[0.98rem] leading-snug font-semibold text-ink">{proposal.title}</span>
      <Impact proposal={proposal} className="mt-auto w-fit rounded-full bg-brand-wash px-2.5 py-1 text-[0.8rem] font-semibold text-brand-ink" />
    </Link>
  )
}

/** A figure in big type with its unit small beside it ("8,02 mln so'm"). */
export function BigMoney({ value, className, unitClass }: { value: number; className?: string; unitClass?: string }) {
  const lang = useLang()
  const parts = compactParts(value, lang)
  return (
    <span className={cn('figure inline-flex items-baseline gap-1.5', className)}>
      <span>{parts.text}</span>
      <span className={cn('text-[0.4em] font-medium opacity-70', unitClass)}>{parts.unit}</span>
    </span>
  )
}
