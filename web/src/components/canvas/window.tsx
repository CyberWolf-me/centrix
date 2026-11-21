// The chrome every window of the review canvas shares: a slim title bar (icon, title, a pulse
// while Centrix works in it, a status on the right) over the body. The research screen's windows
// have the same look (components/run/windows.tsx); this one knows this canvas's window names.

import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'
import type { WindowId } from './model'

export function Window({
  id,
  title,
  icon,
  status,
  active,
  className,
  bodyClassName,
  children,
}: {
  id: WindowId
  title: string
  icon: ReactNode
  status?: ReactNode
  active: boolean
  className?: string
  bodyClassName?: string
  children: ReactNode
}) {
  return (
    <section
      data-window={id}
      aria-label={title}
      className={cn(
        'relative flex min-h-0 min-w-0 flex-col overflow-hidden rounded-[16px] border border-line bg-white text-ink shadow-window transition-[box-shadow,border-color] duration-500',
        active && 'border-violet/50 ring-4 ring-violet/12',
        className,
      )}
    >
      <header className="flex h-9 shrink-0 items-center gap-2 border-b border-line bg-cloud px-3 text-[0.78rem] text-quiet">
        <span className="grid size-5 place-items-center text-ink">{icon}</span>
        <h2 className="font-sans text-[0.78rem] font-semibold tracking-normal text-ink">{title}</h2>
        {active && (
          <span className="relative ml-0.5 flex size-2" aria-hidden="true">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-violet opacity-60" />
            <span className="relative inline-flex size-2 rounded-full bg-violet" />
          </span>
        )}
        <span className="ml-auto min-w-0 truncate">{status}</span>
      </header>
      <div className={cn('relative min-h-0 flex-1', bodyClassName)}>{children}</div>
    </section>
  )
}

/** The quiet line an empty window shows. */
export function Empty({ children }: { children: ReactNode }) {
  return <p className="grid h-full min-h-32 place-items-center px-8 text-center text-[0.82rem] leading-relaxed text-quiet">{children}</p>
}
