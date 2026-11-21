import { useId } from 'react'
import { cn } from '@/lib/utils'

// Centrix's outline (two soft peaks over a rounded body), in the character's own units.
const SHAPE =
  'M32 96 C32 74 33 62 37 52 C39 40 47 31 56 32 C64 33 69 41 72 49 C77 51.5 83 51.5 88 49 C91 41 96 33 104 32 C113 31 121 40 123 52 C127 62 128 74 128 96 C128 124 112 137 80 137 C48 137 32 124 32 96 Z'

/**
 * The mark: Centrix's head, the two peaks of its "M" and its eyes. Reads at 16 px and holds up on ink.
 */
export function Mark({ className, tone = 'light' }: { className?: string; tone?: 'light' | 'dark' }) {
  // Each mark has its own gradient: a shared id would point at a copy that may be hidden
  // (the desktop sidebar on a phone), and the mark would lose its fill.
  const fill = `centrix-mark-fill-${useId().replace(/:/g, '')}`
  // On ink the blue is lifted a step so the mark does not sink into the surface.
  const [top, middle, bottom] = tone === 'dark' ? ['#8bb8ff', '#3f84ff', '#2468f5'] : ['#4f8fff', '#1463ff', '#0b52e0']
  return (
    <svg viewBox="0 0 32 32" className={cn('size-7', className)} aria-hidden="true">
      <defs>
        <linearGradient id={fill} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor={top} />
          <stop offset="0.6" stopColor={middle} />
          <stop offset="1" stopColor={bottom} />
        </linearGradient>
      </defs>
      <g transform="translate(-6 -7.2) scale(0.275)">
        <path d={SHAPE} fill={`url(#${fill})`} />
        <ellipse cx="61" cy="88" rx="12" ry="13.5" fill="#fff"/>
        <ellipse cx="99" cy="88" rx="12" ry="13.5" fill="#fff"/>
        <circle cx="62.5" cy="89.5" r="7" fill="#0d1b2a"/>
        <circle cx="100.5" cy="89.5" r="7" fill="#0d1b2a"/>
        <path d="M72 112 Q80 119 88 112" fill="none" stroke="#07111c" strokeWidth="5" strokeLinecap="round"/>
      </g>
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
