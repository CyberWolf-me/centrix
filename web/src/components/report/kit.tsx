// The few surfaces the report is made of: bento tiles, section heads, small labels.
// Shapes follow DESIGN.md: radius 14-22px, 1px line borders, pills for buttons.

import { ArrowRight, Banknote, FileText, Landmark, LayoutDashboard, MapPinned, Sparkles, Wallet } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { cn } from '@/lib/utils'

/** The report's sections, in reading order. Each one is a view of its own at /b/:id/<path>. */
export const SECTIONS = [
  { id: 'summary', icon: LayoutDashboard, path: '' },
  { id: 'location', icon: MapPinned, path: 'market' },
  { id: 'money', icon: Wallet, path: 'money' },
  { id: 'taxes', icon: Landmark, path: 'taxes' },
  { id: 'loan', icon: Banknote, path: 'loan' },
  { id: 'plan', icon: FileText, path: 'plan' },
] as const

export type SectionId = (typeof SECTIONS)[number]['id']
/** Everything the content area can show: the sections, the conversation, the sources. */
export type ViewId = SectionId | 'ask' | 'sources'

/** /b/:id/<path> opens this view. `market` and the old page names still lead here. */
export const DEEP_LINKS: Record<string, ViewId> = {
  market: 'location',
  location: 'location',
  money: 'money',
  overview: 'summary',
  summary: 'summary',
  taxes: 'taxes',
  loan: 'loan',
  plan: 'plan',
  ask: 'ask',
  sources: 'sources',
}

const PATHS: Record<ViewId, string> = {
  ...(Object.fromEntries(SECTIONS.map((s) => [s.id, s.path])) as Record<SectionId, string>),
  ask: 'ask',
  sources: 'sources',
}

/** The view a /b/:id/<path> shows; the overview for no path or one it does not know. */
export function viewOf(path: string | undefined): ViewId {
  return (path && DEEP_LINKS[path]) || 'summary'
}

/** The address of a view of a business's report. */
export function viewPath(businessId: string, view: ViewId): string {
  const path = PATHS[view]
  return path ? `/b/${businessId}/${path}` : `/b/${businessId}`
}

/** Opens another view of the report (the URL follows). */
export function useGoTo() {
  const navigate = useNavigate()
  const { id } = useParams()
  return (view: ViewId, state?: unknown) => navigate(viewPath(id as string, view), { state })
}

/** Small capital letters above a figure, as on the Watermelon bento cards. */
export function Eyebrow({ children, tone = 'light', className }: { children: ReactNode; tone?: 'light' | 'dark'; className?: string }) {
  return (
    <p
      className={cn(
        'text-[0.7rem] font-semibold uppercase tracking-[0.14em]',
        tone === 'dark' ? 'text-white/55' : 'text-quiet',
        className,
      )}
    >
      {children}
    </p>
  )
}

/**
 * A bento tile: a quiet frame holding a white panel, with a caption and a way to the section
 * underneath. `ink` is for the one tile that matters most.
 */
export function Tile({
  children,
  caption,
  to,
  toLabel,
  tone = 'light',
  className,
  panelClassName,
}: {
  children: ReactNode
  caption?: ReactNode
  to?: SectionId
  toLabel?: string
  tone?: 'light' | 'ink'
  className?: string
  panelClassName?: string
}) {
  const ink = tone === 'ink'
  const { id } = useParams()
  return (
    <article
      className={cn(
        'flex min-w-0 flex-col rounded-[22px] border p-1.5',
        ink ? 'border-ink-soft bg-ink-deep text-white' : 'border-line bg-cloud',
        className,
      )}
    >
      <div
        className={cn(
          'relative flex flex-1 flex-col overflow-hidden rounded-[17px] p-5 sm:p-6',
          ink ? 'bg-ink' : 'border border-line/80 bg-white shadow-[0_1px_2px_rgb(13_27_42/0.04)]',
          panelClassName,
        )}
      >
        {children}
      </div>
      {(caption || to) && (
        <div className={cn('flex min-h-11 items-center justify-between gap-3 px-3.5 pb-1 pt-2.5', ink ? 'text-white/65' : 'text-quiet')}>
          <div className="min-w-0 text-[0.84rem] leading-snug">{caption}</div>
          {to && (
            <Link
              to={viewPath(id as string, to)}
              className={cn(
                'group inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-1 text-[0.82rem] font-medium transition-colors',
                ink ? 'text-white hover:bg-white/10' : 'text-ink hover:bg-white',
              )}
            >
              {toLabel}
              <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
            </Link>
          )}
        </div>
      )}
    </article>
  )
}

/** The head of a report section: its number and icon, a title in the owner's words, a lead line. */
export function SectionHead({
  number,
  icon,
  kicker,
  title,
  lead,
  actions,
}: {
  /** Left out for views outside the numbered sections. */
  number?: number
  icon: ReactNode
  kicker: string
  title: string
  lead?: ReactNode
  actions?: ReactNode
}) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-x-10 gap-y-5 pb-7 sm:pb-9">
      <div className="max-w-[46rem]">
        <p className="flex items-center gap-2.5 text-[0.84rem] font-medium text-quiet">
          <span className="grid size-8 place-items-center rounded-[10px] bg-ink text-brand [&_svg]:size-4" aria-hidden="true">
            {icon}
          </span>
          {number !== undefined && (
            <>
              <span className="num text-ink">{String(number).padStart(2, '0')}</span>
              <span aria-hidden="true" className="h-px w-5 bg-line" />
            </>
          )}
          {kicker}
        </p>
        <h2 className="mt-4 text-[clamp(1.75rem,3.2vw,2.6rem)] font-semibold leading-[1.05] text-ink">{title}</h2>
        {lead && <p className="mt-3 text-[1.02rem] leading-relaxed text-quiet">{lead}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

/** A white window on the canvas with a slim title bar: icon, title, status. */
export function Window({
  title,
  icon,
  status,
  children,
  className,
  bodyClassName,
}: {
  title: ReactNode
  icon?: ReactNode
  status?: ReactNode
  children: ReactNode
  className?: string
  bodyClassName?: string
}) {
  return (
    <section className={cn('min-w-0 overflow-hidden rounded-[18px] border border-line bg-white shadow-window', className)}>
      <div className="flex min-h-11 items-center gap-2.5 border-b border-line bg-cloud/70 px-4 py-2">
        {icon && <span className="text-quiet [&_svg]:size-4" aria-hidden="true">{icon}</span>}
        <h3 className="min-w-0 flex-1 truncate font-sans text-[0.9rem] font-semibold tracking-normal text-ink">{title}</h3>
        {status}
      </div>
      <div className={cn('p-5 sm:p-7', bodyClassName)}>{children}</div>
    </section>
  )
}

export const ICONS = { Banknote, FileText, Landmark, MapPinned, Sparkles, Wallet }
