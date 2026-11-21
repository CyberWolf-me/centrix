import { useId } from 'react'
import { cn } from '@/lib/utils'

/**
 * The mark: Mizon's face, a coin with a sprout. Reads at 16 px and holds up on ink.
 */
export function Mark({ className, tone = 'light' }: { className?: string; tone?: 'light' | 'dark' }) {
  // Each mark has its own gradient: a shared id would point at a copy that may be hidden
  // (the desktop sidebar on a phone), and the coin would lose its fill.
  const fill = `mizon-mark-fill-${useId().replace(/:/g, '')}`
  const leaf = tone === 'dark' ? '#dcf78f' : '#5f8200'
  return (
    <svg viewBox="0 0 32 32" className={cn('size-7', className)} aria-hidden="true">
      <defs>
        <linearGradient id={fill} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#d0f462" />
          <stop offset="1" stopColor="#a9d91f" />
        </linearGradient>
      </defs>
      <path d="M16 8.5 C13 8.5 10.6 6.6 10.4 3.4 C13.6 3.4 16 5.4 16 8.5 Z" fill={leaf} />
      <path d="M16 8 C16 5 18 3 21.2 2.6 C21.6 5.8 19.4 8 16 8 Z" fill={leaf} opacity="0.7" />
      <circle cx="16" cy="19" r="12" fill={`url(#${fill})`} />
      <ellipse cx="11.8" cy="18" rx="1.9" ry="2.7" fill="#0d1b2a" />
      <ellipse cx="20.2" cy="18" rx="1.9" ry="2.7" fill="#0d1b2a" />
      <path d="M13.2 23 Q16 25.6 18.8 23" fill="none" stroke="#0d1b2a" strokeWidth="1.5" strokeLinecap="round" />
    </svg>
  )
}

/** Mark and wordmark. */
export function Logo({ className, tone = 'light' }: { className?: string; tone?: 'light' | 'dark' }) {
  return (
    <span className={cn('inline-flex items-center gap-2', className)}>
      <Mark tone={tone} />
      <span
        className={cn(
          'font-heading text-[1.32rem] font-semibold leading-none tracking-[-0.045em]',
          tone === 'dark' ? 'text-white' : 'text-ink',
        )}
      >
        mizon
      </span>
    </span>
  )
}
