// The few surfaces every workspace view is made of: the head of a view, a white card, a big
// figure, a share bar, an offer row and a proposal as one line.

import { ArrowRight, ExternalLink, Lock, LockOpen } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { MerchantLogo } from '@/components/brand/merchant'
import { brandIn } from '@/lib/brands'
import { compactParts, money, number } from '@/lib/format'
import { useLang } from '@/lib/i18n'
import type { Offer, Proposal, ProposalStatus } from '@/lib/money'
import { productName } from '@/lib/money-text'
import { cn } from '@/lib/utils'
import { shortDate } from '@/lib/workspace'

/** The head of a view: its icon and name, a title in the owner's words, a lead line. */
export function ViewHead({ icon, title, actions }: { icon: ReactNode; kicker?: string; title: string; lead?: ReactNode; actions?: ReactNode }) {
  // The icon and the title, nothing else: the view below speaks for itself.
  return (
    <header className="flex flex-wrap items-center justify-between gap-x-10 gap-y-4 pb-5 sm:pb-6">
      <h1 className="flex min-w-0 items-center gap-3 text-[clamp(1.45rem,2.4vw,1.95rem)] leading-[1.1] font-semibold text-ink">
        <span className="grid size-9 shrink-0 place-items-center rounded-[11px] bg-ink text-brand [&_svg]:size-[1.15rem]" aria-hidden="true">
          {icon}
        </span>
        <span className="min-w-0">{title}</span>
      </h1>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

/** The standard white surface. `tone="ink"` is for the one thing on a view that matters most. */
export function Card({
  title,
  hint,
  action,
  tone = 'paper',
  className,
  children,
}: {
  title?: ReactNode
  hint?: ReactNode
  action?: ReactNode
  tone?: 'paper' | 'ink' | 'wash'
  className?: string
  children: ReactNode
}) {
  const ink = tone === 'ink'
  return (
    <section
      className={cn(
        'min-w-0 rounded-[20px] p-5 sm:p-6',
        ink ? 'bg-ink text-white shadow-panel' : tone === 'wash' ? 'border border-brand-strong/25 bg-brand-wash' : 'border border-line bg-white shadow-card',
        className,
      )}
    >
      {(title || action) && (
        <div className="mb-4 flex items-start justify-between gap-4">
          <div className="min-w-0">
            {title && <h2 className={cn('text-[1.08rem] leading-snug font-semibold', ink ? 'text-white' : 'text-ink')}>{title}</h2>}
            {hint && <p className={cn('mt-1 text-[0.86rem] leading-snug', ink ? 'text-white/60' : 'text-quiet')}>{hint}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

/** A label, a big figure cut to its scale, and a line under it. */
export function Stat({ label, value, note, tone = 'light', share }: { label: string; value: number | null; note?: ReactNode; tone?: 'light' | 'dark'; share?: boolean }) {
  const lang = useLang()
  const dark = tone === 'dark'
  const parts = value === null ? null : share ? { text: number(Math.round(value * 100)), unit: '%' } : compactParts(value, lang)
  return (
    <div className="min-w-0">
      <p className={cn('text-[0.7rem] font-semibold tracking-[0.14em] uppercase', dark ? 'text-white/55' : 'text-quiet')}>{label}</p>
      <p className={cn('figure mt-2 flex flex-wrap items-baseline gap-x-1.5 leading-none font-semibold', dark ? 'text-white' : 'text-ink')}>
        <span className="text-[clamp(1.7rem,2.6vw,2.3rem)]">{parts ? parts.text : '–'}</span>
        {parts && <span className={cn('text-[0.9rem] font-medium', dark ? 'text-white/60' : 'text-quiet')}>{parts.unit}</span>}
      </p>
      {note && <p className={cn('mt-2 text-[0.84rem] leading-snug', dark ? 'text-white/65' : 'text-quiet')}>{note}</p>}
    </div>
  )
}

/** One part of a whole as a bar: the label, the amount, and how much of the whole it is. */
export function ShareBar({ label, amount, share, swatch = 'bg-ink' }: { label: ReactNode; amount: string; share: number; swatch?: string }) {
  const width = `${Math.max(1.5, Math.min(100, share * 100))}%`
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3 text-[0.92rem]">
        <span className="min-w-0 truncate font-medium text-ink">{label}</span>
        <span className="figure shrink-0 text-ink">
          {amount} <span className="text-quiet">· {number(Math.round(share * 100))}%</span>
        </span>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-frost" aria-hidden="true">
        <div className={cn('h-full rounded-full', swatch)} style={{ width }} />
      </div>
    </div>
  )
}

const STATUS_TONE: Record<ProposalStatus, string> = {
  proposed: 'bg-brand text-on-brand',
  approved: 'bg-violet-wash text-violet-ink',
  executing: 'bg-violet-wash text-violet-ink',
  done: 'bg-profit-wash text-profit',
  declined: 'bg-frost text-quiet',
  undone: 'bg-frost text-quiet',
  failed: 'bg-loss-wash text-loss',
}

export function StatusChip({ status }: { status: ProposalStatus }) {
  const { t } = useTranslation()
  return <span className={cn('inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 text-[0.76rem] font-semibold', STATUS_TONE[status])}>{t(`ws.status.${status}`)}</span>
}

/** What a proposal is worth, as "+158 000 so'm a month". */
export function Impact({ proposal, className }: { proposal: Proposal; className?: string }) {
  const { t } = useTranslation()
  const lang = useLang()
  if (!proposal.impact_monthly && !proposal.impact_yearly) return proposal.impact_label ? <span className={className}>{proposal.impact_label}</span> : null
  const monthly = proposal.impact_monthly !== 0
  const value = monthly ? proposal.impact_monthly : proposal.impact_yearly
  return (
    <span className={cn('figure font-semibold', className)}>
      {value > 0 ? '+' : ''}
      {money(value, lang)} <span className="font-medium opacity-70">{t(monthly ? 'ws.impact.month' : 'ws.impact.year')}</span>
    </span>
  )
}

/** A proposal as one line that leads to the Actions view. */
export function ProposalRow({ proposal, to }: { proposal: Proposal; to: string }) {
  return (
    <Link to={to} className="group flex items-center gap-3 rounded-[14px] border border-line bg-white px-4 py-3 transition-colors hover:border-ink/25">
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2 text-[0.98rem] font-semibold text-ink">
          <MerchantLogo name={brandIn(proposal)} size={20} />
          <span className="min-w-0 truncate">{proposal.title}</span>
        </span>
        <Impact proposal={proposal} className="mt-0.5 block text-[0.86rem] text-brand-ink" />
      </span>
      <StatusChip status={proposal.status} />
      <ArrowRight className="size-4 shrink-0 text-quiet transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
    </Link>
  )
}

/** A bank's product on one row: the bank, the rate, the term, and where the figure came from. */
export function OfferRow({ offer, best }: { offer: Offer; best?: boolean }) {
  const { t } = useTranslation()
  const lang = useLang()
  const term = offer.term_months ? t('ws.offer.term.months', { count: offer.term_months }) : t('ws.offer.term.none')
  const how = offer.kind === 'deposit' ? t(offer.flexible ? 'ws.offer.flexible' : 'ws.offer.locked') : undefined
  const day = shortDate(offer.as_of, lang, true)
  // Where the rate comes from stays one hover (or tap on the link) away.
  const source = `${t(offer.source === 'web' ? 'ws.offer.web' : 'ws.offer.file')}, ${t('ws.offer.asof', { date: day })}`
  return (
    <li className={cn('flex items-center gap-2.5 rounded-[14px] border px-3 py-2.5 sm:gap-3 sm:px-4', best ? 'border-brand-strong/40 bg-brand-wash' : 'border-line bg-white')}>
      <MerchantLogo name={offer.bank} size={36} letter />
      <div className="min-w-0 flex-1">
        <p className="truncate text-[0.96rem] font-semibold text-ink">{offer.bank}</p>
        <p className="truncate text-[0.8rem] text-quiet">
          {/* On a phone the term sits here, so the bank's name keeps its room. */}
          <span className="sm:hidden">{term} · </span>
          <span translate="no">{productName(offer, lang)}</span> · {day}
        </p>
      </div>
      <span title={how} className="hidden shrink-0 items-center gap-1 rounded-full bg-white px-2 py-1 text-[0.76rem] font-medium whitespace-nowrap text-quiet ring-1 ring-line sm:inline-flex">
        {offer.kind === 'deposit' && (offer.flexible ? <LockOpen className="size-3 text-profit" aria-hidden="true" /> : <Lock className="size-3" aria-hidden="true" />)}
        {how && <span className="sr-only">{how}, </span>}
        {term}
      </span>
      <p className="figure w-[3.4rem] shrink-0 text-right text-[1.2rem] leading-none font-semibold text-ink">{number(offer.rate, Number.isInteger(offer.rate) ? 0 : 1)}%</p>
      {offer.url ? (
        <a
          href={offer.url}
          target="_blank"
          rel="noreferrer"
          title={source}
          aria-label={`${t('ws.offer.open')}: ${source}`}
          className="-ml-1 grid size-8 shrink-0 place-items-center rounded-full text-quiet hover:bg-cloud hover:text-ink sm:ml-0"
        >
          <ExternalLink className="size-4" aria-hidden="true" />
        </a>
      ) : (
        <span className="size-8 shrink-0" aria-hidden="true" />
      )}
    </li>
  )
}

/** A quiet line for "nothing here yet". */
export function Empty({ children }: { children: ReactNode }) {
  return <p className="rounded-[14px] border border-dashed border-line bg-cloud px-4 py-5 text-[0.92rem] text-quiet">{children}</p>
}

/** The first few rows of a long list, and a button for the rest. */
export function Few<T>({ items, first = 4, children, className }: { items: T[]; first?: number; children: (item: T, index: number) => ReactNode; className?: string }) {
  const { t } = useTranslation()
  const [all, setAll] = useState(false)
  const shown = all ? items : items.slice(0, first)
  return (
    <>
      <ul className={className}>{shown.map(children)}</ul>
      {items.length > first && (
        <button
          type="button"
          onClick={() => setAll(!all)}
          aria-expanded={all}
          className="mt-3 inline-flex h-9 items-center rounded-full border border-line bg-white px-3.5 text-[0.84rem] font-medium text-ink hover:border-ink/40"
        >
          {all ? t('ws.few.less') : t('ws.few.all', { n: items.length })}
        </button>
      )}
    </>
  )
}
