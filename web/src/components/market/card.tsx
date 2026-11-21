// The surface the location page is built from: white, generous, soft-edged.

import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export function Card({
  title,
  hint,
  action,
  className,
  children,
}: {
  title?: ReactNode
  hint?: ReactNode
  action?: ReactNode
  className?: string
  children: ReactNode
}) {
  return (
    <section className={cn('rounded-[20px] border border-line bg-white p-6 sm:p-8', className)}>
      {(title || action) && (
        <div className="mb-6 flex items-start justify-between gap-4">
          <div>
            {title && <h2 className="text-[1.3rem] font-semibold leading-tight text-ink sm:text-[1.45rem]">{title}</h2>}
            {hint && <p className="mt-1.5 max-w-[62ch] text-[0.95rem] leading-relaxed text-quiet">{hint}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}
