// The table of contents beside the document: it shows where the reader is and takes them anywhere.

import { motion, useReducedMotion } from 'motion/react'
import { anchor, goTo } from './sections'
import { cn } from '@/lib/utils'

export interface Entry {
  id: string
  number: number | null
  title: string
}

export function Contents({
  entries,
  current,
  label,
  className,
}: {
  entries: Entry[]
  current: string | null
  label: string
  className?: string
}) {
  const still = useReducedMotion() ?? false
  return (
    <nav aria-label={label} className={className}>
      <ol className="relative space-y-0.5 border-l border-line">
        {entries.map((entry) => {
          const active = entry.id === current
          return (
            <li key={entry.id} className="relative">
              {active && (
                <motion.span
                  layoutId="plan-contents-mark"
                  transition={still ? { duration: 0 } : { type: 'spring', stiffness: 520, damping: 42 }}
                  className="absolute -left-px inset-y-1 w-[3px] rounded-full bg-brand"
                  aria-hidden="true"
                />
              )}
              <a
                href={`#${anchor(entry.id)}`}
                aria-current={active ? 'location' : undefined}
                onClick={(event) => {
                  event.preventDefault()
                  goTo(entry.id, still)
                }}
                className={cn(
                  'flex gap-2.5 rounded-r-lg py-1.5 pl-4 pr-2 text-[0.86rem] leading-snug transition-colors',
                  active ? 'font-medium text-ink' : 'text-quiet hover:bg-white hover:text-ink',
                )}
              >
                <span className={cn('num w-5 shrink-0 text-right', active ? 'text-brand-ink' : 'text-quiet/70')}>
                  {entry.number ?? ''}
                </span>
                <span>{entry.title}</span>
              </a>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}
