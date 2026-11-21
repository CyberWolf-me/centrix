// Named agent cursors on the canvas, in the manner of pen.dev: a crisp arrow with a white rim
// and a soft shadow, and a name tag hanging off its tail. With `x`/`y` the cursor places itself
// (absolute, in px of its positioned parent) and glides when they change.

import type { CSSProperties } from 'react'
import { cn } from '@/lib/utils'

export type CursorRole = 'scout' | 'analyst' | 'tax' | 'writer'

const COLOR: Record<CursorRole, { fill: string; tag: string }> = {
  scout: { fill: '#0e9f9a', tag: '#0a8782' },
  analyst: { fill: '#7c5cff', tag: '#6a48f5' },
  tax: { fill: '#f0477e', tag: '#dc2f69' },
  writer: { fill: '#1c2b3d', tag: '#0d1b2a' },
}

export function AgentCursor({
  role,
  label,
  x,
  y,
  className,
  style,
}: {
  role: CursorRole
  label: string
  x?: number
  y?: number
  className?: string
  style?: CSSProperties
}) {
  const color = COLOR[role]
  const placed = x !== undefined && y !== undefined
  return (
    <span
      aria-hidden="true"
      data-role={role}
      className={cn(
        'pointer-events-none inline-block',
        placed && 'absolute top-0 left-0 transition-transform duration-[900ms] ease-[cubic-bezier(0.22,1,0.36,1)] will-change-transform',
        className,
      )}
      style={placed ? { transform: `translate(${x}px, ${y}px)`, ...style } : style}
    >
      <svg
        width="22"
        height="24"
        viewBox="0 0 22 24"
        className="block drop-shadow-[0_2px_3px_rgb(13_27_42/0.28)]"
      >
        <path
          d="M3.2 2.4 L19 10.6 C 19.9 11.1 19.8 12.4 18.8 12.7 L12.4 14.6 C 12 14.7 11.7 15 11.5 15.4 L8.6 21.3 C 8.1 22.3 6.7 22.1 6.4 21 L1.9 3.8 C 1.6 2.8 2.4 2 3.2 2.4 Z"
          fill={color.fill}
          stroke="#fff"
          strokeWidth="1.7"
          strokeLinejoin="round"
        />
      </svg>
      <span
        className="absolute top-[19px] left-[15px] inline-flex items-center gap-1 rounded-[7px] rounded-tl-[2px] py-[3px] pr-2 pl-1.5 font-sans text-[11.5px] leading-none font-semibold whitespace-nowrap text-white shadow-[0_4px_12px_-4px_rgb(13_27_42/0.45),inset_0_1px_0_rgb(255_255_255/0.22)] ring-1 ring-white/70"
        style={{ background: color.tag }}
      >
        <svg width="11" height="11" viewBox="0 0 12 12" className="shrink-0">
          <rect x="1" y="2.2" width="10" height="7.6" rx="3.8" fill="#fff" opacity="0.95" />
          <circle cx="4.5" cy="6" r="1.1" fill={color.tag} />
          <circle cx="7.5" cy="6" r="1.1" fill={color.tag} />
        </svg>
        {label}
      </span>
    </span>
  )
}
