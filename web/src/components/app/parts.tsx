// The few building blocks every workspace page is made of. Use these rather than
// inventing new surfaces, so the pages read as one product.

import { CircleAlert, CircleCheck, ExternalLink, Info, TriangleAlert } from 'lucide-react'
import type { ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

/** The top of a page: what this page answers, in the owner's words. */
export function PageHeader({
  title,
  lead,
  actions,
}: {
  title: string
  lead?: ReactNode
  actions?: ReactNode
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4 pb-8">
      <div>
        <h1 className="text-[clamp(1.75rem,3vw,2.6rem)] font-semibold leading-[1.08] text-ink">{title}</h1>
        {lead && <p className="mt-3 max-w-[64ch] text-[1.05rem] leading-relaxed text-quiet">{lead}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

/** The standard white surface. `tone="ink"` is for the one thing on a page that matters most. */
export function Panel({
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
  tone?: 'paper' | 'ink'
  className?: string
  children: ReactNode
}) {
  const ink = tone === 'ink'
  return (
    <section
      className={cn(
        'rounded-[20px] p-6 sm:p-8',
        ink ? 'relative overflow-hidden bg-ink text-white shadow-panel' : 'border border-line bg-white shadow-[0_1px_2px_rgb(13_27_42/0.04)]',
        className,
      )}
    >
      {ink && (
        <div className="dotgrid-dark pointer-events-none absolute inset-0 [mask-image:radial-gradient(110%_90%_at_100%_0%,#000_5%,transparent_70%)]" />
      )}
      <div className="relative">
        {(title || action) && (
          <div className="mb-5 flex items-start justify-between gap-4">
            <div>
              {title && (
                <h2 className={cn('text-[1.2rem] font-semibold leading-snug', ink ? 'text-white' : 'text-ink')}>{title}</h2>
              )}
              {hint && <p className={cn('mt-1 text-sm', ink ? 'text-white/60' : 'text-quiet')}>{hint}</p>}
            </div>
            {action}
          </div>
        )}
        {children}
      </div>
    </section>
  )
}

const NOTICE = {
  info: { icon: Info, box: 'bg-sky-wash text-ink', mark: 'text-sky' },
  good: { icon: CircleCheck, box: 'bg-profit-wash text-ink', mark: 'text-profit' },
  warning: { icon: TriangleAlert, box: 'bg-gold-wash text-ink', mark: 'text-gold-ink' },
  danger: { icon: CircleAlert, box: 'bg-loss-wash text-ink', mark: 'text-loss' },
} as const

/** A message with a meaning: the icon and the words carry it, colour only supports. */
export function Notice({
  level = 'info',
  children,
  className,
}: {
  level?: keyof typeof NOTICE
  children: ReactNode
  className?: string
}) {
  const { icon: Icon, box, mark } = NOTICE[level]
  return (
    <div className={cn('flex gap-3 rounded-2xl px-4 py-3.5 text-[0.95rem] leading-relaxed', box, className)}>
      <Icon className={cn('mt-0.5 size-5 shrink-0', mark)} aria-hidden="true" />
      <div>{children}</div>
    </div>
  )
}

/** A small "Why?" beside a number: how it was worked out, in a sentence or two. */
export function Why({ children, tone = 'light' }: { children: ReactNode; tone?: 'light' | 'dark' }) {
  const { t } = useTranslation()
  return (
    <Popover>
      <PopoverTrigger
        className={cn(
          'rounded-full px-2.5 py-1 text-[0.8rem] font-medium transition-colors',
          tone === 'dark'
            ? 'bg-white/10 text-white/80 hover:bg-white/20 hover:text-white'
            : 'bg-violet-wash text-violet-ink hover:bg-violet hover:text-white',
        )}
      >
        {t('app.why')}
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 text-[0.92rem] leading-relaxed text-ink">
        {children}
      </PopoverContent>
    </Popover>
  )
}

export function SourceLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noreferrer"
      className="inline-flex items-center gap-1 rounded text-brand-ink underline decoration-brand/35 underline-offset-4 transition-colors hover:decoration-brand"
    >
      {children}
      <ExternalLink className="size-3.5" aria-hidden="true" />
    </a>
  )
}

/** A label with its value on one ruled line, for lists of facts. Wrap rows in a <dl>. */
export function Row({ label, children, strong }: { label: ReactNode; children: ReactNode; strong?: boolean }) {
  return (
    <div className="flex items-baseline justify-between gap-6 border-b border-line py-3 last:border-b-0">
      <dt className="text-[0.95rem] text-quiet">{label}</dt>
      <dd className={cn('num text-right text-[0.98rem] text-ink', strong && 'font-semibold')}>{children}</dd>
    </div>
  )
}

/** The look of the one main action on a view: ink, white text, a pill. */
export const cta =
  'inline-flex h-12 items-center justify-center gap-2.5 rounded-full bg-ink px-6 font-heading text-[0.92rem] font-semibold text-white transition-[background-color,transform] hover:-translate-y-0.5 hover:bg-ink-soft active:translate-y-0 disabled:pointer-events-none disabled:opacity-60'

/** The brand action (apply, start): brand with ink text. */
export const ctaBrand =
  'inline-flex h-12 items-center justify-center gap-2.5 rounded-full bg-brand px-6 font-heading text-[0.92rem] font-semibold text-on-brand shadow-cta transition-[background-color,transform] hover:-translate-y-0.5 hover:bg-brand-hover active:translate-y-0 disabled:pointer-events-none disabled:opacity-60'

/** A quieter companion to `cta`: an outlined pill. */
export const ctaQuiet =
  'inline-flex h-12 items-center justify-center gap-2 rounded-full border border-line bg-white px-5 text-[0.95rem] font-semibold text-ink transition-colors hover:border-ink/35 disabled:pointer-events-none disabled:opacity-60'

export function PageLoading() {
  return (
    <div className="space-y-5" aria-busy="true">
      <Skeleton className="h-10 w-80" />
      <Skeleton className="h-56 w-full rounded-[22px]" />
      <div className="grid gap-5 lg:grid-cols-2">
        <Skeleton className="h-64 rounded-[22px]" />
        <Skeleton className="h-64 rounded-[22px]" />
      </div>
    </div>
  )
}

export function PageError({ onRetry }: { onRetry?: () => void }) {
  const { t } = useTranslation()
  return (
    <Notice level="danger">
      <p>{t('common.loadFailed')}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="mt-2 font-medium text-brand-ink underline underline-offset-4">
          {t('common.retry')}
        </button>
      )}
    </Notice>
  )
}
