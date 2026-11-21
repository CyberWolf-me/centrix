// A business's main screen, a bento of cards: the month in four figures, money in and out by
// month, the voice accountant, the tax due, Centrix's suggestions, who owes and the health score.

import { ArrowDownLeft, ArrowRight, ArrowUpRight, CircleAlert, Landmark, Percent, Wallet } from 'lucide-react'
import { motion, useReducedMotion } from 'motion/react'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { compact, money } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { BusinessProfile, MonthRow, Obligation } from '@/lib/money'
import { cn } from '@/lib/utils'
import { profileName, shortDate, useWorkspaceData, waiting } from '@/lib/workspace'
import { MerchantLogo } from '@/components/brand/merchant'
import { BigMoney, InsightCard, Monogram, Orb } from './kit'
import { viewPath } from './nav'

const SHORT: Record<'uz' | 'ru' | 'en', string[]> = {
  uz: ['yan', 'fev', 'mar', 'apr', 'may', 'iyn', 'iyl', 'avg', 'sen', 'okt', 'noy', 'dek'],
  ru: ['янв', 'фев', 'мар', 'апр', 'май', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
}

interface BusinessTax {
  kind: 'business'
  regime_label: string
  turnover_monthly: { base: number; tax: number }
  social_monthly?: { amount: number }
}

function greeting(): 'morning' | 'day' | 'evening' {
  const hour = new Date().getHours()
  return hour < 12 ? 'morning' : hour < 18 ? 'day' : 'evening'
}

function Tile({ label, value, share, icon, tone }: { label: string; value: number; share?: boolean; icon: React.ReactNode; tone: string }) {
  const { t } = useTranslation()
  return (
    <div className="min-w-0 rounded-[22px] border border-line/70 bg-white p-4 shadow-card">
      <div className="flex items-center justify-between gap-2">
        <span className="grid size-9 place-items-center rounded-[30%] [&_svg]:size-4.5" style={{ background: `${tone}18`, color: tone }} aria-hidden="true">
          {icon}
        </span>
      </div>
      <p className="mt-3 truncate text-[0.8rem] text-quiet">{label}</p>
      <p className="mt-0.5 text-[1.5rem] leading-tight font-semibold tracking-[-0.02em] text-ink">
        {value < 0 && '−'}
        {share ? <span className="figure">{Math.round(Math.abs(value) * 100)}%</span> : <BigMoney value={Math.abs(value)} unitClass="text-[0.78rem] text-quiet" />}
      </p>
      <span className="sr-only">{t('ws.biz.per_month')}</span>
    </div>
  )
}

/** Money in and out for each month, side by side; a tap shows the month's figures. */
function MonthBars({ months }: { months: MonthRow[] }) {
  const { t } = useTranslation()
  const lang = useLang()
  const still = useReducedMotion()
  const top = Math.max(1, ...months.flatMap((m) => [m.income, m.outflow]))
  const [picked, setPicked] = useState(months.length - 1)
  const on = months[picked]
  return (
    <div>
      {on && (
        <div className="mb-4 flex flex-wrap items-end gap-x-6 gap-y-2">
          <div>
            <p className="flex items-center gap-1.5 text-[0.78rem] text-quiet">
              <span className="size-2 rounded-full bg-brand" />
              {t('ws.biz.in')}
            </p>
            <p className="figure text-[1.15rem] font-semibold text-ink">{money(on.income, lang)}</p>
          </div>
          <div>
            <p className="flex items-center gap-1.5 text-[0.78rem] text-quiet">
              <span className="size-2 rounded-full bg-[#a5b4cf]" />
              {t('ws.biz.out')}
            </p>
            <p className="figure text-[1.15rem] font-semibold text-ink">{money(on.outflow, lang)}</p>
          </div>
          <div>
            <p className="text-[0.78rem] text-quiet">{t('ws.biz.net')}</p>
            <p className={cn('figure text-[1.15rem] font-semibold', on.net >= 0 ? 'text-profit' : 'text-loss')}>
              {on.net >= 0 ? '+' : '−'}
              {money(Math.abs(on.net), lang)}
            </p>
          </div>
        </div>
      )}
      <div className="flex h-44 items-end gap-3">
        {months.map((m, index) => (
          <button
            key={m.month}
            type="button"
            onClick={() => setPicked(index)}
            onPointerEnter={() => setPicked(index)}
            aria-label={`${m.month}: ${money(m.income, lang)} / ${money(m.outflow, lang)}`}
            className={cn('flex h-full min-w-0 flex-1 flex-col justify-end rounded-[14px] px-1.5 pt-2 transition-colors', index === picked ? 'bg-brand-wash/70' : 'hover:bg-cloud')}
          >
            <span className="flex h-full items-end justify-center gap-1">
              {[
                { value: m.income, color: 'bg-brand' },
                { value: m.outflow, color: 'bg-[#a5b4cf]' },
              ].map((bar, i) => (
                <motion.span
                  key={i}
                  className={cn('block w-full max-w-7 rounded-t-[8px] rounded-b-[3px]', bar.color)}
                  initial={{ height: still ? `${(bar.value / top) * 100}%` : '2%' }}
                  animate={{ height: `${Math.max(2, (bar.value / top) * 100)}%` }}
                  transition={{ duration: 0.7, delay: still ? 0 : index * 0.06 + i * 0.05, ease: [0.2, 0.8, 0.2, 1] }}
                />
              ))}
            </span>
            <span className={cn('mt-1.5 mb-1 block text-center text-[0.76rem]', index === picked ? 'font-semibold text-ink' : 'text-quiet')}>
              {SHORT[lang][Number(m.month.slice(5, 7)) - 1]}
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}

function Box({ title, action, children, className }: { title?: string; action?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn('min-w-0 rounded-[24px] border border-line/70 bg-white p-5 shadow-card', className)}>
      {(title || action) && (
        <div className="mb-4 flex items-center justify-between gap-3">
          {title && <h2 className="text-[1.02rem] font-semibold text-ink">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

function SeeAll({ to, label }: { to: string; label: string }) {
  return (
    <Link to={to} className="group inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-[0.84rem] font-medium text-brand-ink hover:bg-brand-wash">
      {label}
      <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
    </Link>
  )
}

function Owed({ item, today }: { item: Obligation; today: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  const late = item.due ? item.due < today : false
  return (
    <li className="flex items-center gap-3 py-2.5">
      <MerchantLogo name={item.counterparty} size={38} fallback={<Monogram name={item.counterparty || '?'} size={38} />} />
      <span className="min-w-0 flex-1">
        <span translate="no" className="block truncate text-[0.92rem] font-medium text-ink">{item.counterparty}</span>
        <span className={cn('block truncate text-[0.78rem]', late ? 'font-medium text-loss' : 'text-quiet')}>
          {t(item.kind === 'receivable' || item.kind === 'lent' ? 'ws.biz.owes_you' : 'ws.biz.you_owe')}
          {item.due && ` · ${shortDate(item.due, lang)}`}
        </span>
      </span>
      <span className={cn('figure shrink-0 text-[0.94rem] font-semibold', item.kind === 'receivable' || item.kind === 'lent' ? 'text-profit' : 'text-ink')}>{compact(item.amount, lang)}</span>
    </li>
  )
}

export default function BusinessHome() {
  const { t } = useTranslation()
  const lang = useLang()
  const workspace = useWorkspaceData()
  const id = String(workspace.id)
  const name = profileName(workspace)
  const profile = workspace.profile as BusinessProfile
  const months = (workspace.months ?? []).slice(-6)
  const open = waiting(workspace.proposals)
  const tax = (workspace.tax as unknown as BusinessTax | null)?.kind === 'business' ? (workspace.tax as unknown as BusinessTax) : null
  const taxDue = tax ? tax.turnover_monthly.tax + (tax.social_monthly?.amount ?? 0) : 0
  const owed = workspace.obligations.filter((o) => o.status === 'open' && ['receivable', 'payable', 'lent', 'borrowed'].includes(o.kind)).slice(0, 4)
  const gaps = workspace.cashflow?.gaps ?? []
  const summary = workspace.summary
  const health = workspace.health
  const [today] = useState(() => new Date().toISOString().slice(0, 10))

  return (
    <>
      <header className="mb-5 flex flex-wrap items-end gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1">
          <p className="text-[0.86rem] text-quiet">{t(`ws.hello.${greeting()}`)}</p>
          <h1 className="truncate text-[1.7rem] leading-tight font-semibold tracking-[-0.02em] text-ink sm:text-[2rem]">{name || t('ws.over.title.plain')}</h1>
        </div>
        {tax && <span className="rounded-full border border-line bg-white px-3 py-1 text-[0.82rem] font-medium text-ink shadow-card">{tax.regime_label}</span>}
        {profile.district && <span className="rounded-full border border-line bg-white px-3 py-1 text-[0.82rem] text-quiet shadow-card">{profile.district}</span>}
      </header>

      <div className="grid grid-cols-2 gap-3 @4xl:grid-cols-4">
        <Tile label={t('ws.biz.in.month')} value={summary?.income_monthly ?? 0} icon={<ArrowDownLeft />} tone="#1463ff" />
        <Tile label={t('ws.biz.out.month')} value={summary?.outflow_monthly ?? 0} icon={<ArrowUpRight />} tone="#7c5cff" />
        <Tile
          label={t('ws.biz.net.month')}
          value={(summary?.income_monthly ?? 0) - (summary?.outflow_monthly ?? 0)}
          icon={<Wallet />}
          tone="#0f9d58"
        />
        <Tile label={t('ws.biz.margin')} value={summary?.income_monthly ? ((summary.income_monthly - summary.outflow_monthly) / summary.income_monthly) : 0} share icon={<Percent />} tone="#c2185b" />
      </div>

      <div className="mt-4 grid grid-cols-1 items-start gap-4 @4xl:grid-cols-3">
        <Box
          title={t('ws.biz.flow')}
          action={<SeeAll to={viewPath(id, 'cashflow')} label={t('ws.biz.forecast')} />}
          className="self-stretch @4xl:col-span-2"
        >
          {months.length ? <MonthBars months={months} /> : <p className="text-[0.9rem] text-quiet">{t('ws.month.none')}</p>}
          {gaps.length > 0 && (
            <Link to={viewPath(id, 'cashflow')} className="mt-4 flex items-center gap-3 rounded-[16px] bg-gold-wash px-4 py-3 text-[0.88rem] text-gold-ink">
              <CircleAlert className="size-4.5 shrink-0" aria-hidden="true" />
              <span className="min-w-0 flex-1">{t('ws.biz.gap', { date: shortDate(gaps[0].date, lang), amount: money(gaps[0].short_by, lang) })}</span>
              <ArrowRight className="size-4 shrink-0" aria-hidden="true" />
            </Link>
          )}
        </Box>

        <Link
          to={viewPath(id, 'ledger')}
          className="group relative flex min-h-64 flex-col self-stretch overflow-hidden rounded-[24px] bg-ink p-5 text-white shadow-lift"
        >
          <div aria-hidden="true" className="pointer-events-none absolute -right-16 -bottom-20 size-64 rounded-full bg-[radial-gradient(circle,color-mix(in_srgb,var(--brand-bright)_45%,transparent),transparent_65%)]" />
          <div aria-hidden="true" className="pointer-events-none absolute -top-10 -left-10 size-48 rounded-full bg-[radial-gradient(circle,rgb(167_139_250/0.3),transparent_65%)]" />
          <p className="relative text-[0.78rem] font-semibold tracking-[0.12em] text-white/55 uppercase">{t('ws.biz.voice.kicker')}</p>
          <p className="relative mt-2 max-w-[16rem] text-[1.3rem] leading-snug font-semibold">{t('ws.biz.voice.title')}</p>
          <p className="relative mt-2 max-w-[17rem] text-[0.86rem] text-white/60">{t('ws.biz.voice.example')}</p>
          <span className="relative mt-auto flex items-end justify-between pt-6">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-[0.88rem] font-semibold text-ink transition-transform group-hover:-translate-y-0.5">
              {t('ws.biz.voice.go')}
              <ArrowRight className="size-4" aria-hidden="true" />
            </span>
            <Orb size={84} />
          </span>
        </Link>

        <Box
          title={t('ws.over.proposals')}
          action={workspace.proposals.length > 0 ? <SeeAll to={viewPath(id, 'actions')} label={t('ws.over.proposals.all')} /> : undefined}
          className="@4xl:col-span-2"
        >
          {open.length ? (
            <div className="-mx-1 flex snap-x gap-3 overflow-x-auto px-1 pb-1 @2xl:grid @2xl:grid-cols-2 @2xl:overflow-visible">
              {open.slice(0, 4).map((proposal) => (
                <InsightCard key={proposal.id} proposal={proposal} to={`${viewPath(id, 'actions')}#p${proposal.id}`} className="w-[15.5rem] shrink-0 snap-start @2xl:w-auto" />
              ))}
            </div>
          ) : (
            <div className="flex items-center gap-4 rounded-[18px] bg-cloud p-4">
              <Orb size={46} />
              <p className="min-w-0 flex-1 text-[0.9rem] text-quiet">{t(summary ? 'ws.over.proposals.none' : 'ws.month.review.later')}</p>
              <Link to={`/w/${id}/run`} className="inline-flex shrink-0 items-center gap-1 rounded-full bg-ink px-3.5 py-2 text-[0.84rem] font-semibold text-white">
                {t('ws.month.review.short')}
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </div>
          )}
        </Box>

        <div className="space-y-4">
          {tax && (
            <Link to={viewPath(id, 'taxes')} className="group block rounded-[24px] bg-[linear-gradient(150deg,#c2185b,#f0477e)] p-5 text-white shadow-lift">
              <div className="flex items-center justify-between">
                <span className="grid size-10 place-items-center rounded-[30%] bg-white/15" aria-hidden="true">
                  <Landmark className="size-5" />
                </span>
                <ArrowUpRight className="size-5 text-white/70 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
              </div>
              <p className="mt-4 text-[0.82rem] text-white/75">{t('ws.biz.tax.title')}</p>
              <p className="mt-0.5 text-[1.8rem] leading-tight font-semibold">
                <BigMoney value={taxDue} unitClass="text-[0.9rem] text-white/80" />
              </p>
              <p className="mt-1 text-[0.8rem] text-white/70">{t('ws.biz.tax.note', { base: compact(tax.turnover_monthly.base, lang) })}</p>
            </Link>
          )}
          {owed.length > 0 && (
            <Box title={t('ws.biz.owed')} action={<SeeAll to={viewPath(id, 'loans')} label={t('ws.over.proposals.all')} />}>
              <ul className="-my-2 divide-y divide-line/70">
                {owed.map((item) => (
                  <Owed key={item.id} item={item} today={today} />
                ))}
              </ul>
            </Box>
          )}
          {health && (
            <Box>
              <div className="flex items-center gap-4">
                <HealthRing points={health.points} />
                <div className="min-w-0">
                  <p className="text-[0.95rem] font-semibold text-ink">{t('ws.health')}</p>
                  <p className="mt-0.5 text-[0.82rem] text-quiet">{t('ws.health.note')}</p>
                </div>
              </div>
            </Box>
          )}
        </div>
      </div>
    </>
  )
}

function HealthRing({ points }: { points: number }) {
  const still = useReducedMotion()
  const radius = 26
  const round = 2 * Math.PI * radius
  const share = Math.max(0, Math.min(1, points / 100))
  const color = points >= 70 ? '#0f9d58' : points >= 45 ? '#e2b203' : '#e5484d'
  return (
    <span className="relative grid size-16 shrink-0 place-items-center">
      <svg viewBox="0 0 64 64" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="32" cy="32" r={radius} fill="none" stroke="#eef1f5" strokeWidth="7" />
        <motion.circle
          cx="32"
          cy="32"
          r={radius}
          fill="none"
          stroke={color}
          strokeWidth="7"
          strokeLinecap="round"
          strokeDasharray={round}
          initial={{ strokeDashoffset: still ? round * (1 - share) : round }}
          animate={{ strokeDashoffset: round * (1 - share) }}
          transition={{ duration: 1, ease: [0.2, 0.8, 0.2, 1] }}
        />
      </svg>
      <span className="figure text-[1.05rem] font-semibold text-ink">{points}</span>
    </span>
  )
}
