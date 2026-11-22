import { useId } from 'react'
import { cn } from '@/lib/utils'

/**
 * The mark: Centrix's face in a apricot tile. A dark visor with two LED eyes, and the antenna
 * dot at the corner. Reads at 16 px and holds up on ink.
 */
export function Mark({ className, tone = 'light' }: { className?: string; tone?: 'light' | 'dark' }) {
  // Each mark has its own gradient: a shared id would point at a copy that may be hidden
  // (the desktop sidebar on a phone), and the tile would lose its fill.
  const fill = `pal-mark-fill-${useId().replace(/:/g, '')}`
  return (
    <svg viewBox="0 0 32 32" className={cn('size-7', className)} aria-hidden="true">
      <defs>
        <linearGradient id={fill} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ffa455" />
          <stop offset="1" stopColor="#f4710d" />
        </linearGradient>
      </defs>
      <rect x="1" y="3" width="28" height="28" rx="10" fill={`url(#${fill})`} />
      <rect x="5" y="12" width="20" height="11" rx="5.5" fill={tone === 'dark' ? '#07111c' : '#0d1b2a'} />
      <circle cx="11.2" cy="17.5" r="1.9" fill="#ffbd70" />
      <circle cx="18.8" cy="17.5" r="1.9" fill="#ffbd70" />
      <circle cx="27" cy="4.6" r="3.4" fill="#7c5cff" stroke={tone === 'dark' ? '#0d1b2a' : '#eef1f5'} strokeWidth="1.6" />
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
        centrix
      </span>
    </span>
  )
}
