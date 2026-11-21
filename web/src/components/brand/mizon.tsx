// Mizon, the agent: a round coin with a face and a two-leaf sprout (money that grows). Two small
// floating hands hold what it is working with; the eyes, mouth and sprout change with the mood.
// Everything is one SVG, coloured from the tokens (--brand...), so a recolour is a token change.
// Motion is CSS (the `mizon` block in index.css) and stops when the visitor prefers reduced motion.

import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export type MizonMood =
  | 'idle'
  | 'listen'
  | 'search'
  | 'read'
  | 'think'
  | 'count'
  | 'write'
  | 'happy'
  | 'celebrate'
  | 'sleep'

export type MizonLook = 'left' | 'right' | 'up' | 'down' | 'center' | 'follow' | { x: number; y: number }

type Point = [number, number]

const INK = 'var(--color-ink)'
const BRAND = 'var(--brand)'
const BRAND_STRONG = 'var(--brand-strong)'
const BRAND_DEEP = 'var(--brand-deep)'

// Where the two hands rest per mood: [left, right], in SVG units.
const HANDS: Record<MizonMood, [Point, Point]> = {
  idle: [[26, 104], [134, 104]],
  listen: [[30, 78], [134, 106]],
  search: [[28, 106], [126, 84]],
  read: [[50, 126], [110, 126]],
  think: [[28, 108], [118, 116]],
  count: [[52, 128], [112, 122]],
  write: [[30, 108], [116, 122]],
  happy: [[24, 92], [136, 92]],
  celebrate: [[22, 58], [138, 58]],
  sleep: [[34, 118], [126, 118]],
}

function lookOffset(look: MizonLook | undefined): Point {
  if (!look || look === 'center' || look === 'follow') return [0, 0]
  if (look === 'left') return [-1, 0]
  if (look === 'right') return [1, 0]
  if (look === 'up') return [0, -1]
  if (look === 'down') return [0, 1]
  return [Math.max(-1, Math.min(1, look.x)), Math.max(-1, Math.min(1, look.y))]
}

/** The eyes turn towards the pointer. Off while the visitor prefers reduced motion. */
function useFollow(enabled: boolean, ref: React.RefObject<SVGSVGElement | null>): Point {
  const [at, setAt] = useState<Point>([0, 0])
  useEffect(() => {
    if (!enabled || typeof window === 'undefined') return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    let frame = 0
    const move = (event: PointerEvent) => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        const box = ref.current?.getBoundingClientRect()
        if (!box) return
        const dx = (event.clientX - (box.left + box.width / 2)) / 260
        const dy = (event.clientY - (box.top + box.height / 2)) / 260
        setAt([Math.max(-1, Math.min(1, dx)), Math.max(-1, Math.min(1, dy))])
      })
    }
    window.addEventListener('pointermove', move, { passive: true })
    return () => {
      window.removeEventListener('pointermove', move)
      cancelAnimationFrame(frame)
    }
  }, [enabled, ref])
  return at
}

function Eye({ x, mood }: { x: number; mood: MizonMood }) {
  if (mood === 'happy' || mood === 'celebrate') {
    return <path d={`M${x - 7} 85 Q${x} 74 ${x + 7} 85`} fill="none" stroke={INK} strokeWidth="4" strokeLinecap="round" />
  }
  if (mood === 'sleep') {
    return <path d={`M${x - 7} 84 Q${x} 90 ${x + 7} 84`} fill="none" stroke={INK} strokeWidth="3.5" strokeLinecap="round" />
  }
  const tall = mood === 'listen' ? 9.5 : mood === 'read' || mood === 'write' || mood === 'count' ? 6.5 : 8
  return (
    <g className="mizon-eye">
      <ellipse cx={x} cy="84" rx="6" ry={tall} fill={INK} />
      <circle cx={x - 2} cy={84 - tall * 0.4} r="2" fill="#fff" />
    </g>
  )
}

function Mouth({ mood, voice }: { mood: MizonMood; voice?: number }) {
  if (voice !== undefined && voice > 0) {
    return <ellipse cx="80" cy="104" rx="6.5" ry={2 + Math.min(1, voice) * 7} fill={INK} />
  }
  if (mood === 'happy' || mood === 'celebrate') {
    return <path d="M69 100 Q80 116 91 100 Z" fill={INK} stroke={INK} strokeWidth="2" strokeLinejoin="round" />
  }
  if (mood === 'sleep' || mood === 'listen') return <circle cx="80" cy="104" r="3" fill={INK} />
  if (mood === 'think') return <path d="M75 104 H86" stroke={INK} strokeWidth="3.5" strokeLinecap="round" />
  return <path d="M73 101 Q80 108 87 101" fill="none" stroke={INK} strokeWidth="3.5" strokeLinecap="round" />
}

function Hand({ at, side, className }: { at: Point; side: 'l' | 'r'; className?: string }) {
  return (
    <g className="mizon-move" style={{ transform: `translate(${at[0]}px, ${at[1]}px)` }}>
      <g className={cn(side === 'l' ? 'mizon-hand-l' : 'mizon-hand-r', className)}>
        <circle r="9.5" fill={BRAND} stroke={BRAND_STRONG} strokeOpacity="0.55" strokeWidth="1.5" />
        <circle cx="-2.5" cy="-3" r="3" fill="#fff" opacity="0.45" />
      </g>
    </g>
  )
}

/** What Mizon holds or shows for a mood. Drawn over the body, under the hands. */
function Prop({ mood }: { mood: MizonMood }) {
  if (mood === 'search') {
    return (
      <g className="mizon-lens">
        <line x1="136" y1="78" x2="147" y2="92" stroke={INK} strokeWidth="5" strokeLinecap="round" />
        <circle cx="126" cy="64" r="15" fill="#fff" fillOpacity="0.55" stroke={INK} strokeWidth="4.5" />
        <path d="M117 60 Q121 53 128 53" fill="none" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" />
      </g>
    )
  }
  if (mood === 'read') {
    return (
      <g>
        <rect x="54" y="112" width="52" height="40" rx="6" fill="#fff" stroke="var(--color-line)" strokeWidth="1.5" />
        <rect className="mizon-readline" x="60" y="119" width="40" height="6" rx="3" fill="var(--color-violet)" opacity="0.28" />
        {[122, 130, 138, 146].map((y, i) => (
          <line key={y} x1="61" x2={i === 3 ? 84 : 99} y1={y} y2={y} stroke={INK} strokeOpacity="0.5" strokeWidth="2.4" strokeLinecap="round" />
        ))}
      </g>
    )
  }
  if (mood === 'think') {
    return (
      <g fill="var(--color-violet)">
        <circle className="mizon-ping" cx="122" cy="44" r="4" />
        <circle className="mizon-ping" cx="133" cy="31" r="5.5" style={{ animationDelay: '0.25s' }} />
        <circle className="mizon-ping" cx="146" cy="15" r="7" style={{ animationDelay: '0.5s' }} />
      </g>
    )
  }
  if (mood === 'count') {
    return (
      <g>
        <rect x="56" y="110" width="48" height="44" rx="7" fill={INK} />
        <rect x="61" y="115" width="38" height="11" rx="3" fill={BRAND} />
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <rect
            key={i}
            className={i === 1 || i === 3 ? 'mizon-key' : undefined}
            style={i === 3 ? { animationDelay: '0.5s' } : undefined}
            x={62 + (i % 3) * 13}
            y={131 + Math.floor(i / 3) * 10}
            width="10"
            height="7"
            rx="2"
            fill="#fff"
            opacity="0.85"
          />
        ))}
      </g>
    )
  }
  if (mood === 'write') {
    return (
      <g>
        <rect x="60" y="118" width="46" height="34" rx="6" fill="#fff" stroke="var(--color-line)" strokeWidth="1.5" />
        <path
          className="mizon-scribble"
          d="M66 130 q5 -7 10 0 t10 0 t10 0 M66 142 q5 -7 10 0 t10 0"
          fill="none"
          stroke="var(--color-violet)"
          strokeWidth="2.6"
          strokeLinecap="round"
          pathLength="100"
        />
        <g className="mizon-pen">
          <path d="M102 132 L124 108 L130 114 L108 138 Z" fill={INK} />
          <path d="M102 132 L108 138 L100 141 Z" fill="var(--color-gold)" />
        </g>
      </g>
    )
  }
  if (mood === 'listen') {
    return (
      <g fill="none" stroke="var(--color-violet)" strokeWidth="3.5" strokeLinecap="round">
        <path className="mizon-ping" d="M22 66 Q16 78 22 90" />
        <path className="mizon-ping" d="M13 58 Q3 78 13 98" style={{ animationDelay: '0.3s' }} />
      </g>
    )
  }
  if (mood === 'happy') {
    return (
      <g fill="var(--color-gold)">
        <path className="mizon-pop" d="M136 44 l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3 Z" />
        <path className="mizon-pop" d="M24 50 l2 5 5 2 -5 2 -2 5 -2 -5 -5 -2 5 -2 Z" style={{ animationDelay: '0.15s' }} />
      </g>
    )
  }
  if (mood === 'celebrate') {
    const bits: [number, number, string, number][] = [
      [30, 26, 'var(--color-violet)', 0],
      [52, 12, 'var(--color-gold)', 0.2],
      [80, 6, 'var(--color-sky)', 0.45],
      [108, 12, 'var(--color-rose)', 0.1],
      [132, 26, 'var(--color-violet)', 0.35],
      [146, 46, 'var(--color-gold)', 0.55],
      [14, 46, 'var(--color-sky)', 0.3],
    ]
    return (
      <g>
        {bits.map(([x, y, fill, delay], i) =>
          i % 2 ? (
            <circle key={i} className="mizon-confetti" cx={x} cy={y} r="3.4" fill={fill} style={{ animationDelay: `${delay}s` }} />
          ) : (
            <rect key={i} className="mizon-confetti" x={x - 3} y={y - 3} width="6.5" height="6.5" rx="1.5" fill={fill} style={{ animationDelay: `${delay}s` }} />
          ),
        )}
      </g>
    )
  }
  if (mood === 'sleep') {
    return (
      <g fill="var(--color-quiet)" fontFamily="var(--font-display)" fontWeight="700">
        <text className="mizon-z" x="118" y="46" fontSize="15">z</text>
        <text className="mizon-z mizon-z2" x="131" y="29" fontSize="20">z</text>
      </g>
    )
  }
  return null
}

/**
 * Mizon, the agent. `look="follow"` follows the pointer. The drawing is square; `size` is its
 * width in pixels (a className with a width wins).
 */
export function Mizon({
  mood = 'idle',
  size = 96,
  look,
  className,
  label,
  voice,
}: {
  mood?: MizonMood
  size?: number
  look?: MizonLook
  className?: string
  label?: string
  /** While Mizon speaks: the voice level, 0..1. Above 0 the mouth opens with it. */
  voice?: number
}) {
  const raw = useId()
  const id = raw.replace(/[^a-zA-Z0-9_-]/g, '')
  const ids = { light: `ml${id}`, shade: `ms${id}` }
  const svg = useRef<SVGSVGElement>(null)
  const follow = useFollow(look === 'follow', svg)
  const busy = mood === 'read' || mood === 'write' || mood === 'count'
  const [dx, dy] = busy ? [0, 0.9] : mood === 'think' ? [0.7, -0.9] : mood === 'search' ? [0.9, -0.4] : look === 'follow' ? follow : lookOffset(look)
  const [left, right] = HANDS[mood]
  const hop = mood === 'happy' || mood === 'celebrate'

  return (
    <svg
      ref={svg}
      viewBox="0 0 160 160"
      width={size}
      height={size}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      data-mood={mood}
      className={cn('mizon shrink-0 overflow-visible select-none', className)}
    >
      <defs>
        <radialGradient id={ids.light} cx="32%" cy="22%" r="70%">
          <stop offset="0" stopColor="#fff" stopOpacity="0.75" />
          <stop offset="0.55" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
        <linearGradient id={ids.shade} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.5" stopColor="#0d1b2a" stopOpacity="0" />
          <stop offset="1" stopColor="#0d1b2a" stopOpacity="0.16" />
        </linearGradient>
      </defs>

      <ellipse className="mizon-shadow" cx="80" cy="150" rx="30" ry="4.5" fill="#0d1b2a" opacity="0.14" />

      <g className={hop ? 'mizon-hop' : mood === 'sleep' ? 'mizon-slow' : 'mizon-float'}>
        {/* The sprout: droops asleep, stands up when things go well. */}
        <g className="mizon-sprout" style={{ transform: mood === 'sleep' ? 'rotate(28deg)' : hop ? 'rotate(-6deg)' : undefined }}>
          <path d="M80 44 Q79 34 80 26" fill="none" stroke={BRAND_DEEP} strokeWidth="3.4" strokeLinecap="round" />
          <path d="M80 28 C70 28 63 22 62 12 C73 12 80 18 80 28 Z" fill={BRAND_STRONG} />
          <path d="M80 26 C80 17 86 11 96 10 C97 20 90 26 80 26 Z" fill={BRAND} stroke={BRAND_STRONG} strokeWidth="1.5" strokeLinejoin="round" />
        </g>

        {/* The coin. */}
        <circle cx="80" cy="88" r="46" fill={BRAND} />
        <circle cx="80" cy="88" r="46" fill={`url(#${ids.shade})`} />
        <circle cx="80" cy="88" r="46" fill={`url(#${ids.light})`} />
        <circle cx="80" cy="88" r="45.2" fill="none" stroke={BRAND_STRONG} strokeOpacity="0.55" strokeWidth="1.6" />
        <circle cx="80" cy="88" r="39" fill="none" stroke={BRAND_STRONG} strokeOpacity="0.28" strokeWidth="1.4" strokeDasharray="1.5 5" strokeLinecap="round" />

        {/* The face follows the look. */}
        <g className="mizon-move" style={{ transform: `translate(${dx * 4}px, ${dy * 3.2}px)` }}>
          <circle cx="56" cy="99" r="6.5" fill="var(--color-rose)" opacity="0.28" />
          <circle cx="104" cy="99" r="6.5" fill="var(--color-rose)" opacity="0.28" />
          <Eye x={64} mood={mood} />
          <Eye x={96} mood={mood} />
          <Mouth mood={mood} voice={voice} />
        </g>

        <Prop mood={mood} />
        <Hand at={left} side="l" className={mood === 'celebrate' ? 'mizon-wave-l' : mood === 'count' ? 'mizon-tap' : undefined} />
        <Hand at={right} side="r" className={mood === 'celebrate' ? 'mizon-wave-r' : mood === 'count' ? 'mizon-tap' : undefined} />
      </g>
    </svg>
  )
}

/** Mizon's speech bubble. `tail` points at Mizon. */
export function MizonSays({
  children,
  tail = 'left',
  tone = 'light',
  className,
}: {
  children: ReactNode
  tail?: 'left' | 'right' | 'bottom' | 'none'
  tone?: 'light' | 'dark'
  className?: string
}) {
  const fill = tone === 'dark' ? '#0d1b2a' : '#ffffff'
  return (
    <div
      className={cn(
        'relative rounded-[1.15rem] px-4 py-3 text-[0.95rem] leading-snug shadow-bubble',
        tone === 'dark' ? 'bg-ink text-white' : 'bg-white text-ink',
        className,
      )}
    >
      {children}
      {tail !== 'none' && (
        <svg
          aria-hidden="true"
          width="14"
          height="16"
          viewBox="0 0 14 16"
          className={cn(
            'absolute',
            tail === 'left' && 'top-1/2 -left-[9px] -translate-y-1/2',
            tail === 'right' && 'top-1/2 -right-[9px] -translate-y-1/2 -scale-x-100',
            tail === 'bottom' && '-bottom-[11px] left-7 -rotate-90',
          )}
        >
          <path d="M14 1 C 9 4 4 6 0.5 8 C 4 10 9 12 14 15 Z" fill={fill} />
        </svg>
      )}
    </div>
  )
}
