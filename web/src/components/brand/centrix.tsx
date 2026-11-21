// Centrix, the agent: a soft blue figure whose head rises in two rounded peaks, the "M" of its
// name. "Centrix" means scales, so its two small floating hands are the pans: level at rest, one up
// and one down while it weighs something. The hands hold what it is working with; the eyes, the
// mouth and the peaks change with the mood.
// Everything is one SVG, coloured from the tokens (--brand...), so a recolour is a token change.
// Motion is CSS (the `centrix` block in index.css) and stops when the visitor prefers reduced motion.

import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export type CentrixMood =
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

export type CentrixLook = 'left' | 'right' | 'up' | 'down' | 'center' | 'follow' | { x: number; y: number }

type Point = [number, number]

const INK = 'var(--color-ink)'
const FACE = 'var(--color-ink-deep)' // the mouth: the darkest ink, so it holds on the blue
const BRAND = 'var(--brand)'
const BRAND_STRONG = 'var(--brand-strong)'
const BRAND_BRIGHT = 'var(--brand-bright)'
const BRAND_HOVER = 'var(--brand-hover)'

// The body under the peaks, and one peak (the left; the right is its mirror).
const BODY = 'M32 96 C32 76 33 64 37 56 C46 51 64 52.5 80 52.5 C96 52.5 114 51 123 56 C127 64 128 76 128 96 C128 124 112 137 80 137 C48 137 32 124 32 96 Z'
const PEAK = 'M34 68 C34 48 42 32 55 32 C67 32 73 46 76 66 Z'

// Where the two hands rest per mood: [left, right], in SVG units.
const HANDS: Record<CentrixMood, [Point, Point]> = {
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

function lookOffset(look: CentrixLook | undefined): Point {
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

function Eye({ x, mood, look }: { x: number; mood: CentrixMood; look: Point }) {
  if (mood === 'happy' || mood === 'celebrate') {
    return <path d={`M${x - 9} 90 Q${x} 75 ${x + 9} 90`} fill="none" stroke="#fff" strokeWidth="5.5" strokeLinecap="round" />
  }
  if (mood === 'sleep') {
    return <path d={`M${x - 8} 86 Q${x} 93 ${x + 8} 86`} fill="none" stroke="#fff" strokeWidth="4.5" strokeLinecap="round" />
  }
  const tall = mood === 'listen' ? 13 : mood === 'read' || mood === 'write' || mood === 'count' ? 10 : 11.5
  return (
    <g className="centrix-eye">
      <ellipse cx={x} cy="86" rx="10" ry={tall} fill="#fff" />
      {/* The pupil turns towards what Centrix looks at. */}
      <g className="centrix-move" style={{ transform: `translate(${look[0] * 3.4}px, ${look[1] * 3.6}px)` }}>
        <circle cx={x} cy="87" r="5.8" fill={INK} />
        <circle cx={x - 2} cy="84.6" r="2" fill="#fff" />
      </g>
    </g>
  )
}

function Mouth({ mood, voice }: { mood: CentrixMood; voice?: number }) {
  if (voice !== undefined && voice > 0) {
    return <ellipse cx="80" cy="106" rx="6.5" ry={2 + Math.min(1, voice) * 6} fill={FACE} />
  }
  if (mood === 'happy' || mood === 'celebrate') {
    return <path d="M70 102 Q80 117 90 102 Z" fill={FACE} stroke={FACE} strokeWidth="2" strokeLinejoin="round" />
  }
  if (mood === 'sleep' || mood === 'listen') return <circle cx="80" cy="106" r="3.2" fill={FACE} />
  if (mood === 'think') return <path d="M75 106 H86" stroke={FACE} strokeWidth="3.6" strokeLinecap="round" />
  return <path d="M73 103 Q80 110 87 103" fill="none" stroke={FACE} strokeWidth="3.6" strokeLinecap="round" />
}

function Hand({ at, side, className }: { at: Point; side: 'l' | 'r'; className?: string }) {
  return (
    <g className="centrix-move" style={{ transform: `translate(${at[0]}px, ${at[1]}px)` }}>
      <g className={cn(side === 'l' ? 'centrix-hand-l' : 'centrix-hand-r', className)}>
        <circle r="9.5" fill={BRAND_BRIGHT} stroke={BRAND_STRONG} strokeOpacity="0.6" strokeWidth="1.5" />
        <circle cx="-2.5" cy="-3" r="3" fill="#fff" opacity="0.55" />
      </g>
    </g>
  )
}

/** What Centrix holds or shows for a mood. Drawn over the body, under the hands. */
function Prop({ mood }: { mood: CentrixMood }) {
  if (mood === 'search') {
    return (
      <g className="centrix-lens">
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
        <rect className="centrix-readline" x="60" y="119" width="40" height="6" rx="3" fill="var(--color-violet)" opacity="0.28" />
        {[122, 130, 138, 146].map((y, i) => (
          <line key={y} x1="61" x2={i === 3 ? 84 : 99} y1={y} y2={y} stroke={INK} strokeOpacity="0.5" strokeWidth="2.4" strokeLinecap="round" />
        ))}
      </g>
    )
  }
  if (mood === 'think') {
    return (
      <g fill="var(--color-violet)">
        <circle className="centrix-ping" cx="122" cy="44" r="4" />
        <circle className="centrix-ping" cx="133" cy="31" r="5.5" style={{ animationDelay: '0.25s' }} />
        <circle className="centrix-ping" cx="146" cy="15" r="7" style={{ animationDelay: '0.5s' }} />
      </g>
    )
  }
  if (mood === 'count') {
    return (
      <g>
        <rect x="56" y="110" width="48" height="44" rx="7" fill={INK} />
        <rect x="61" y="115" width="38" height="11" rx="3" fill={BRAND_BRIGHT} />
        {[0, 1, 2, 3, 4, 5].map((i) => (
          <rect
            key={i}
            className={i === 1 || i === 3 ? 'centrix-key' : undefined}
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
          className="centrix-scribble"
          d="M66 130 q5 -7 10 0 t10 0 t10 0 M66 142 q5 -7 10 0 t10 0"
          fill="none"
          stroke="var(--color-violet)"
          strokeWidth="2.6"
          strokeLinecap="round"
          pathLength="100"
        />
        <g className="centrix-pen">
          <path d="M102 132 L124 108 L130 114 L108 138 Z" fill={INK} />
          <path d="M102 132 L108 138 L100 141 Z" fill="var(--color-gold)" />
        </g>
      </g>
    )
  }
  if (mood === 'listen') {
    return (
      <g fill="none" stroke="var(--color-violet)" strokeWidth="3.5" strokeLinecap="round">
        <path className="centrix-ping" d="M22 66 Q16 78 22 90" />
        <path className="centrix-ping" d="M13 58 Q3 78 13 98" style={{ animationDelay: '0.3s' }} />
      </g>
    )
  }
  if (mood === 'happy') {
    return (
      <g fill="var(--color-gold)">
        <path className="centrix-pop" d="M136 44 l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3 Z" />
        <path className="centrix-pop" d="M24 50 l2 5 5 2 -5 2 -2 5 -2 -5 -5 -2 5 -2 Z" style={{ animationDelay: '0.15s' }} />
      </g>
    )
  }
  if (mood === 'celebrate') {
    const bits: [number, number, string, number][] = [
      [30, 26, 'var(--color-violet)', 0],
      [52, 12, 'var(--color-gold)', 0.2],
      [80, 6, 'var(--color-teal)', 0.45],
      [108, 12, 'var(--color-rose)', 0.1],
      [132, 26, 'var(--color-violet)', 0.35],
      [146, 46, 'var(--color-gold)', 0.55],
      [14, 46, 'var(--color-teal)', 0.3],
    ]
    return (
      <g>
        {bits.map(([x, y, fill, delay], i) =>
          i % 2 ? (
            <circle key={i} className="centrix-confetti" cx={x} cy={y} r="3.4" fill={fill} style={{ animationDelay: `${delay}s` }} />
          ) : (
            <rect key={i} className="centrix-confetti" x={x - 3} y={y - 3} width="6.5" height="6.5" rx="1.5" fill={fill} style={{ animationDelay: `${delay}s` }} />
          ),
        )}
      </g>
    )
  }
  if (mood === 'sleep') {
    return (
      <g fill="var(--color-quiet)" fontFamily="var(--font-display)" fontWeight="700">
        <text className="centrix-z" x="118" y="46" fontSize="15">z</text>
        <text className="centrix-z centrix-z2" x="131" y="29" fontSize="20">z</text>
      </g>
    )
  }
  return null
}

/**
 * Centrix, the agent. `look="follow"` follows the pointer. The drawing is square; `size` is its
 * width in pixels (a className with a width wins).
 */
export function Centrix({
  mood = 'idle',
  size = 96,
  look,
  className,
  label,
  voice,
}: {
  mood?: CentrixMood
  size?: number
  look?: CentrixLook
  className?: string
  label?: string
  /** While Centrix speaks: the voice level, 0..1. Above 0 the mouth opens with it. */
  voice?: number
}) {
  const raw = useId()
  const id = raw.replace(/[^a-zA-Z0-9_-]/g, '')
  const ids = { body: `mb${id}`, light: `ml${id}` }
  const svg = useRef<SVGSVGElement>(null)
  const follow = useFollow(look === 'follow', svg)
  const busy = mood === 'read' || mood === 'write' || mood === 'count'
  const gaze: Point = busy ? [0, 0.9] : mood === 'think' ? [0.7, -0.9] : mood === 'search' ? [0.9, -0.4] : look === 'follow' ? follow : lookOffset(look)
  const [dx, dy] = gaze
  const [left, right] = HANDS[mood]
  const hop = mood === 'happy' || mood === 'celebrate'
  // The peaks: up when things go well, drooping asleep, one cocked while it listens or thinks.
  const tilt: [number, number] = mood === 'sleep' ? [-24, 24] : hop ? [5, -5] : mood === 'listen' ? [-12, 0] : mood === 'think' ? [0, 10] : [0, 0]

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
      className={cn('centrix shrink-0 overflow-visible select-none', className)}
    >
      <defs>
        {/* One gradient in drawing units, so the peaks and the body read as one shape. */}
        <linearGradient id={ids.body} x1="0" y1="30" x2="0" y2="138" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor={BRAND_BRIGHT} />
          <stop offset="0.55" stopColor={BRAND} />
          <stop offset="1" stopColor={BRAND_HOVER} />
        </linearGradient>
        <radialGradient id={ids.light} cx="54" cy="52" r="64" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#fff" stopOpacity="0.5" />
          <stop offset="0.62" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
      </defs>

      <ellipse className="centrix-shadow" cx="80" cy="150" rx="30" ry="4.5" fill="#0d1b2a" opacity="0.14" />

      <g className={hop ? 'centrix-hop' : mood === 'sleep' ? 'centrix-slow' : 'centrix-float'}>
        {/* The two peaks, behind the body so they can tilt. */}
        <g className="centrix-peak" style={{ transform: `rotate(${tilt[0]}deg)` }}>
          <path d={PEAK} fill={`url(#${ids.body})`} />
          <path d={PEAK} fill={`url(#${ids.light})`} />
        </g>
        <g transform="translate(160 0) scale(-1 1)">
          <path className="centrix-peak" d={PEAK} fill={`url(#${ids.body})`} style={{ transform: `rotate(${-tilt[1]}deg)` }} />
        </g>

        {/* The body, lit softly from the upper left. */}
        <path d={BODY} fill={`url(#${ids.body})`} />
        <path d={BODY} fill={`url(#${ids.light})`} />

        {/* The face leans a little towards what Centrix looks at; the pupils go further. */}
        <g className="centrix-move" style={{ transform: `translate(${dx * 2}px, ${dy * 1.6}px)` }}>
          <ellipse cx="47" cy="103" rx="7" ry="5" fill="#ff9ec4" opacity="0.7" />
          <ellipse cx="113" cy="103" rx="7" ry="5" fill="#ff9ec4" opacity="0.7" />
          <Eye x={62} mood={mood} look={gaze} />
          <Eye x={98} mood={mood} look={gaze} />
          <Mouth mood={mood} voice={voice} />
        </g>

        <Prop mood={mood} />
        <Hand at={left} side="l" className={mood === 'celebrate' ? 'centrix-wave-l' : mood === 'count' ? 'centrix-tap' : undefined} />
        <Hand at={right} side="r" className={mood === 'celebrate' ? 'centrix-wave-r' : mood === 'count' ? 'centrix-tap' : undefined} />
      </g>
    </svg>
  )
}

/** Centrix's speech bubble. `tail` points at Centrix. */
export function CentrixSays({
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
