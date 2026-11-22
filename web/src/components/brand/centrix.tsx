// Centrix, the agent: a small floating apricot companion with a dark glass visor. Its eyes are a
// dot-matrix of LEDs that change with the mood; two floating hands hold what it is working with.
// Everything is one SVG. Motion is CSS (see the `agent A` block in index.css) plus a light
// ticker for the LEDs; both stop when the visitor prefers reduced motion.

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

// ---------------------------------------------------------------- the LED field

const COLS = 19
const ROWS = 9
const PITCH = 3.25
const GX = 80 - ((COLS - 1) / 2) * PITCH
const GY = 70 - ((ROWS - 1) / 2) * PITCH

type Cells = Float32Array

const EYE = {
  open: ['.###.', '#####', '#####', '#####', '#####', '.###.'],
  big: ['.###.', '#####', '#####', '#####', '#####', '#####', '.###.'],
  line: ['#####'],
  half: ['#####', '#####', '.###.'],
  happy: ['.###.', '#...#', '#...#'],
  closed: ['#...#', '.###.'],
}

const DOT = ['.#.', '###', '.#.']

const DIGITS = [
  ['###', '#.#', '#.#', '#.#', '###'],
  ['.#.', '##.', '.#.', '.#.', '###'],
  ['###', '..#', '###', '#..', '###'],
  ['###', '..#', '.##', '..#', '###'],
  ['#.#', '#.#', '###', '..#', '..#'],
  ['###', '#..', '###', '..#', '###'],
  ['###', '#..', '###', '#.#', '###'],
  ['###', '..#', '..#', '.#.', '.#.'],
  ['###', '#.#', '###', '#.#', '###'],
  ['###', '#.#', '###', '..#', '###'],
]

function stamp(cells: Cells, pattern: string[], col: number, row: number, level = 1, rows: [number, number] = [0, ROWS - 1]) {
  pattern.forEach((line, r) => {
    const y = row + r
    if (y < rows[0] || y > rows[1]) return
    for (let c = 0; c < line.length; c++) {
      const x = col + c
      if (line[c] !== '#' || x < 0 || x >= COLS) continue
      const i = y * COLS + x
      cells[i] = Math.max(cells[i], level)
    }
  })
}

function eyes(cells: Cells, pattern: string[], dx: number, dy: number, row: number, level = 1) {
  stamp(cells, pattern, 3 + dx, row + dy, level)
  stamp(cells, pattern, 11 + dx, row + dy, level)
}

/** What the visor shows at time `t` (ms). `dx`/`dy` is where Centrix looks; `seed` staggers blinks. */
function frame(mood: CentrixMood, t: number, dx: number, dy: number, seed: number): Cells {
  const cells = new Float32Array(COLS * ROWS)
  const period = 3400 + seed * 1900
  const blinking = (t + seed * 997) % period < 150

  switch (mood) {
    case 'idle': {
      // Now and then a glance to one side, when nothing else steers the eyes.
      const glance =
        dx === 0 && dy === 0 && Math.floor((t + seed * 3000) / 2600) % 5 === 3 ? (seed > 0.5 ? 2 : -2) : 0
      if (blinking) eyes(cells, EYE.line, dx + glance, dy, 4)
      else eyes(cells, EYE.open, dx + glance, dy, 1)
      break
    }
    case 'listen':
      if (blinking) eyes(cells, EYE.line, dx, dy, 4)
      else eyes(cells, EYE.big, dx, dy, 1)
      break
    case 'search': {
      // The eyes sweep side to side with a fading trail: scanning.
      const phase = (t % 1500) / 1500
      const tri = phase < 0.5 ? phase * 2 : 2 - phase * 2
      const pos = Math.round(tri * 6 - 3)
      const back = phase < 0.5 ? -1 : 1
      eyes(cells, EYE.half, pos + back * 2, 0, 3, 0.14)
      eyes(cells, EYE.half, pos + back, 0, 3, 0.36)
      eyes(cells, EYE.half, pos, 0, 3, 1)
      break
    }
    case 'read': {
      // Line by line: three steps to the right, then back to the start of the next line.
      const step = Math.floor(t / 420) % 4
      const x = step === 3 ? -1 : step - 1
      if (blinking) eyes(cells, EYE.line, x, 0, 5)
      else eyes(cells, EYE.half, x, 0, 4)
      break
    }
    case 'write': {
      const x = Math.round(Math.sin(t / 380)) + 1
      if (blinking) eyes(cells, EYE.line, x, 0, 5)
      else eyes(cells, EYE.half, x, 0, 4)
      break
    }
    case 'think': {
      // Three dots that rise one after another.
      const beat = Math.floor(t / 260) % 5
      ;[4, 8, 12].forEach((col, i) => {
        const up = beat === i ? 1 : 0
        stamp(cells, DOT, col, 3 - up, up ? 1 : 0.5)
      })
      break
    }
    case 'count': {
      // An odometer: the right digit runs fastest, each rolls up into the next.
      const speeds = [0.35, 1.6, 6.5]
      ;[3, 8, 13].forEach((col, i) => {
        const p = (t / 1000) * speeds[i] + seed * 7 + i * 3
        const value = Math.floor(p) % 10
        const f = p - Math.floor(p)
        const roll = Math.round(Math.max(0, (f - 0.55) / 0.45) * 6)
        stamp(cells, DIGITS[value], col, 2 - roll, 1, [2, 6])
        stamp(cells, DIGITS[(value + 1) % 10], col, 8 - roll, 1, [2, 6])
      })
      break
    }
    case 'happy':
      eyes(cells, EYE.happy, dx, 0, 2)
      stamp(cells, ['#...#', '.###.'], 7, 6, 0.85)
      break
    case 'celebrate': {
      eyes(cells, EYE.happy, 0, 0, 1)
      stamp(cells, ['#####', '.###.'], 7, 5, 1)
      // Sparkles in the corners of the visor.
      const twinkle = Math.floor(t / 180)
      ;[
        [0, 0],
        [18, 0],
        [0, 8],
        [18, 8],
        [9, 0],
        [1, 4],
        [17, 4],
      ].forEach(([c, r], i) => {
        if ((twinkle + i * 2) % 4 === 0) cells[r * COLS + c] = 0.9
      })
      break
    }
    case 'sleep': {
      const breathe = 0.3 + 0.2 * (0.5 + 0.5 * Math.sin(t / 900))
      eyes(cells, EYE.closed, 0, 0, 4, breathe)
      break
    }
  }
  return cells
}

// While Centrix speaks: a small equaliser mouth under the eyes, in the same LEDs.
const MOUTH = [0.45, 0.75, 0.95, 1, 0.95, 0.75, 0.45]
const MOUTH_COL = 6

function mouth(cells: Cells, voice: number, t: number, still: boolean) {
  for (let r = ROWS - 2; r < ROWS; r++) for (let c = MOUTH_COL - 1; c <= MOUTH_COL + MOUTH.length; c++) cells[r * COLS + c] = 0
  MOUTH.forEach((shape, i) => {
    const col = MOUTH_COL + i
    if (still) {
      if (i > 0 && i < MOUTH.length - 1) cells[(ROWS - 1) * COLS + col] = 0.8
      return
    }
    const wobble = 0.62 + 0.38 * Math.sin(t / 70 + i * 1.9)
    const height = Math.min(1, voice * 1.6) * shape * wobble
    cells[(ROWS - 1) * COLS + col] = Math.min(1, 0.45 + height)
    if (height > 0.36) cells[(ROWS - 2) * COLS + col] = Math.min(1, 0.25 + height)
  })
}

// ---------------------------------------------------------------- pose: hands and props

type Point = [number, number]

const HANDS: Record<CentrixMood, [Point, Point]> = {
  idle: [
    [25, 104],
    [135, 104],
  ],
  listen: [
    [25, 106],
    [139, 64],
  ],
  search: [
    [25, 106],
    [124, 112],
  ],
  read: [
    [50, 126],
    [110, 122],
  ],
  think: [
    [25, 106],
    [106, 118],
  ],
  count: [
    [55, 130],
    [103, 114],
  ],
  write: [
    [40, 128],
    [104, 116],
  ],
  happy: [
    [21, 94],
    [139, 94],
  ],
  celebrate: [
    [19, 54],
    [141, 54],
  ],
  sleep: [
    [34, 120],
    [126, 120],
  ],
}

const WORKING: CentrixMood[] = ['search', 'read', 'think', 'count', 'write']
const FAST: CentrixMood[] = ['count', 'search', 'think', 'celebrate']

function lookOffset(look: CentrixLook | undefined): [number, number] {
  if (!look || look === 'center' || look === 'follow') return [0, 0]
  if (look === 'left') return [-2, 0]
  if (look === 'right') return [2, 0]
  if (look === 'up') return [0, -1]
  if (look === 'down') return [0, 1]
  const clamp = (v: number) => Math.max(-1, Math.min(1, v))
  return [Math.round(clamp(look.x) * 2), Math.round(clamp(look.y))]
}

function prefersStill(): boolean {
  return typeof window !== 'undefined' && (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false)
}

/** Milliseconds since mount, ticking only while there is something to animate. */
function useTicker(interval: number): number {
  const [t, setT] = useState(0)
  useEffect(() => {
    if (prefersStill()) return
    const start = performance.now()
    const timer = window.setInterval(() => setT(performance.now() - start), interval)
    return () => window.clearInterval(timer)
  }, [interval])
  return t
}

/** Where the pointer is, relative to the element, in whole LED steps. */
function useFollow(enabled: boolean, ref: React.RefObject<SVGSVGElement | null>): [number, number] {
  const [at, setAt] = useState<[number, number]>([0, 0])
  useEffect(() => {
    if (!enabled || prefersStill()) return
    let frameId = 0
    const onMove = (event: PointerEvent) => {
      cancelAnimationFrame(frameId)
      frameId = requestAnimationFrame(() => {
        const box = ref.current?.getBoundingClientRect()
        if (!box) return
        const vx = event.clientX - (box.left + box.width / 2)
        const vy = event.clientY - (box.top + box.height * 0.42)
        const step = (v: number, near: number, far: number) =>
          Math.abs(v) < near ? 0 : Math.sign(v) * (Math.abs(v) < far ? 1 : 2)
        const next: [number, number] = [step(vx, box.width * 0.35, box.width * 1.6), Math.max(-1, Math.min(1, step(vy, box.height * 0.4, 1e9)))]
        setAt((prev) => (prev[0] === next[0] && prev[1] === next[1] ? prev : next))
      })
    }
    window.addEventListener('pointermove', onMove, { passive: true })
    return () => {
      cancelAnimationFrame(frameId)
      window.removeEventListener('pointermove', onMove)
    }
  }, [enabled, ref])
  return at
}

function Hand({ at, fill, side, className }: { at: Point; fill: string; side: 'l' | 'r'; className?: string }) {
  return (
    <g className="pal-move" style={{ transform: `translate(${at[0]}px, ${at[1]}px)` }}>
      <g className={cn(side === 'l' ? 'pal-hand-l' : 'pal-hand-r', className)}>
        <circle r="10" fill={fill} />
        <circle r="10" fill="none" stroke="#7a3300" strokeOpacity="0.22" strokeWidth="1" />
        <ellipse cx="-3" cy="-4" rx="4" ry="2.6" fill="#fff" opacity="0.4" />
      </g>
    </g>
  )
}

/** The prop for the mood, drawn under the hands so the hands seem to hold it. */
function Prop({ mood, ids }: { mood: CentrixMood; ids: { glass: string } }) {
  switch (mood) {
    case 'search':
      return (
        <g className="pal-pop">
          <g className="pal-lens">
            <line x1="124" y1="112" x2="134" y2="96" stroke="#0d1b2a" strokeWidth="5" strokeLinecap="round" />
            <circle cx="140" cy="84" r="14" fill={`url(#${ids.glass})`} stroke="#0d1b2a" strokeWidth="3.5" />
            <path d="M131 79 a10 10 0 0 1 8 -5" fill="none" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" opacity="0.9" />
          </g>
        </g>
      )
    case 'read':
      return (
        <g className="pal-pop">
          <g transform="rotate(-5 80 116)">
            <rect x="50" y="94" width="60" height="44" rx="5" fill="#fff" stroke="#dde3ea" />
            <rect x="57" y="101" width="26" height="3.4" rx="1.7" fill="#0d1b2a" />
            {[109, 115, 121, 127].map((y, i) => (
              <rect key={y} x="57" y={y} width={i === 3 ? 30 : 46} height="2.6" rx="1.3" fill="#c9d2dc" />
            ))}
            <rect className="pal-readline" x="55" y="107.6" width="50" height="5.4" rx="2.7" fill="#ff8a1f" opacity="0.28" />
          </g>
        </g>
      )
    case 'count':
      return (
        <g className="pal-pop">
          <rect x="57" y="96" width="46" height="44" rx="7" fill="#0d1b2a" />
          <rect x="62" y="101" width="36" height="10" rx="2.5" fill="#3e200c" />
          <text x="96" y="109" textAnchor="end" fontSize="7.5" fontFamily="JetBrains Mono Variable, monospace" fill="#ffbd70">
            16.4
          </text>
          {[0, 1, 2].map((r) =>
            [0, 1, 2].map((c) => (
              <rect
                key={`${r}${c}`}
                x={63 + c * 12}
                y={115 + r * 8}
                width="9"
                height="5.5"
                rx="1.8"
                fill={r === 2 && c === 2 ? '#ff8a1f' : '#2a3d52'}
                className={r === 1 && c === 2 ? 'pal-key' : undefined}
              />
            )),
          )}
        </g>
      )
    case 'write':
      return (
        <g className="pal-pop">
          <g transform="rotate(-7 66 116)">
            <rect x="40" y="96" width="52" height="40" rx="5" fill="#fff" stroke="#dde3ea" />
            <rect x="46" y="102" width="22" height="3.2" rx="1.6" fill="#0d1b2a" />
            <rect x="46" y="109" width="38" height="2.4" rx="1.2" fill="#c9d2dc" />
            <path
              className="pal-scribble"
              d="M46 120 q4 -5 8 0 t8 0 t8 0 t8 0 M46 128 q4 -5 8 0 t8 0 t6 0"
              fill="none"
              stroke="#7c5cff"
              strokeWidth="2"
              strokeLinecap="round"
            />
          </g>
        </g>
      )
    default:
      return null
  }
}

/** The pen sits over the hand that holds it. */
function Pen() {
  return (
    <g className="pal-pop">
      <g className="pal-pen">
        <g transform="translate(104 116) rotate(38)">
          <rect x="-3.2" y="-22" width="6.4" height="24" rx="3" fill="#0d1b2a" />
          <rect x="-3.2" y="-22" width="6.4" height="6" rx="3" fill="#ff8a1f" />
          <path d="M-3.2 2 L0 8 L3.2 2 Z" fill="#0d1b2a" />
        </g>
      </g>
    </g>
  )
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
  /** While Centrix speaks: the voice level, 0..1. Above 0 the visor shows an LED mouth. */
  voice?: number
}) {
  const raw = useId()
  const id = raw.replace(/[^a-zA-Z0-9_-]/g, '')
  const ids = {
    body: `cb${id}`,
    shade: `cs${id}`,
    visor: `cv${id}`,
    glow: `cg${id}`,
    hand: `ch${id}`,
    glass: `cl${id}`,
  }
  const svg = useRef<SVGSVGElement>(null)
  const [seed] = useState(() => Math.random())
  const t = useTicker(FAST.includes(mood) ? 60 : 90)
  const follow = useFollow(look === 'follow', svg)
  const [dx, dy] = look === 'follow' ? follow : lookOffset(look)
  const cells = frame(mood, t, dx, dy, seed)
  if (voice !== undefined && voice > 0) mouth(cells, voice, t, prefersStill())
  const working = WORKING.includes(mood)
  const [left, right] = HANDS[mood]
  const face = mood === 'read' || mood === 'write' || mood === 'count' ? [0, 1.6] : [dx * 1.3, dy * 1.4]

  return (
    <svg
      ref={svg}
      // A little larger than its box (about an eighth): the drawing has air around it, and the
      // box keeps its size, so nothing around the robot moves.
      viewBox="9 9 142 142"
      width={size}
      height={size}
      role={label ? 'img' : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      data-mood={mood}
      className={cn('pal shrink-0 overflow-visible select-none', className)}
    >
      <defs>
        <radialGradient id={ids.body} cx="34%" cy="24%" r="85%">
          <stop offset="0" stopColor="#ffcf9f" />
          <stop offset="0.42" stopColor="#ff9e4a" />
          <stop offset="1" stopColor="#ee650a" />
        </radialGradient>
        <linearGradient id={ids.shade} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0.55" stopColor="#7a3300" stopOpacity="0" />
          <stop offset="1" stopColor="#7a3300" stopOpacity="0.28" />
        </linearGradient>
        <radialGradient id={ids.hand} cx="35%" cy="30%" r="80%">
          <stop offset="0" stopColor="#ffc68a" />
          <stop offset="1" stopColor="#ff7d15" />
        </radialGradient>
        <linearGradient id={ids.visor} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#1d3248" />
          <stop offset="1" stopColor="#060f19" />
        </linearGradient>
        <radialGradient id={ids.glass} cx="40%" cy="35%" r="70%">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0.85" />
          <stop offset="1" stopColor="#ffe7cd" stopOpacity="0.55" />
        </radialGradient>
        <filter id={ids.glow} x="-20%" y="-40%" width="140%" height="180%">
          <feGaussianBlur stdDeviation="1.25" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* The shadow on the ground breathes with the float. */}
      <ellipse
        className={cn('pal-shadow', mood === 'sleep' && 'pal-slow')}
        cx="80"
        cy="143"
        rx="27"
        ry="4"
        fill="#0d1b2a"
        opacity="0.13"
      />

      <g className={cn('pal-float', mood === 'sleep' && 'pal-slow', mood === 'celebrate' && 'pal-hop')}>
        <g className="pal-move" style={{ transform: `translate(0px, ${mood === 'sleep' ? 5 : 0}px)` }}>
          {/* Antenna: violet and pulsing while Centrix works. */}
          <path d="M86 31 Q 90 20 98 15" fill="none" stroke="#ee650a" strokeWidth="3.2" strokeLinecap="round" />
          {working && <circle className="pal-ping" cx="99" cy="14" r="5" fill="none" stroke="#7c5cff" strokeWidth="1.6" />}
          <circle
            cx="99"
            cy="14"
            r="5"
            fill={working ? '#7c5cff' : mood === 'sleep' ? '#e2ae83' : '#ffbd70'}
            stroke={working ? '#5b3fe0' : '#ee650a'}
            strokeWidth="1.4"
            style={{ transition: 'fill .3s' }}
          />

          {/* Ear pods. */}
          <rect x="22" y="58" width="12" height="24" rx="6" fill="#ee650a" />
          <rect x="126" y="58" width="12" height="24" rx="6" fill="#ee650a" />
          <rect x="24.5" y="64" width="3" height="12" rx="1.5" fill="#ffbd70" opacity={mood === 'sleep' ? 0.25 : 0.7} />
          <rect x="132.5" y="64" width="3" height="12" rx="1.5" fill="#ffbd70" opacity={mood === 'sleep' ? 0.25 : 0.7} />

          {/* Body. */}
          <path
            d="M80 28 C 114 28 131 45 131 76 C 131 108 112 126 80 126 C 48 126 29 108 29 76 C 29 45 46 28 80 28 Z"
            fill={`url(#${ids.body})`}
          />
          <path
            d="M80 28 C 114 28 131 45 131 76 C 131 108 112 126 80 126 C 48 126 29 108 29 76 C 29 45 46 28 80 28 Z"
            fill={`url(#${ids.shade})`}
          />
          <ellipse cx="57" cy="41" rx="13" ry="6" fill="#fff" opacity="0.42" transform="rotate(-24 57 41)" />
          <ellipse cx="80" cy="112" rx="24" ry="5" fill="#fff" opacity="0.1" />

          {/* Visor and its LEDs; the face leans a little towards where Centrix looks. */}
          <g className="pal-move" style={{ transform: `translate(${face[0]}px, ${face[1]}px)` }}>
            <rect x="39" y="49" width="82" height="42" rx="21" fill={`url(#${ids.visor})`} />
            <rect x="39.75" y="49.75" width="80.5" height="40.5" rx="20.25" fill="none" stroke="#ffc07f" strokeOpacity="0.28" strokeWidth="1.5" />
            <g filter={`url(#${ids.glow})`}>
              {Array.from(cells, (level, i) => {
                const c = i % COLS
                const r = Math.floor(i / COLS)
                return (
                  <circle
                    key={i}
                    cx={GX + c * PITCH}
                    cy={GY + r * PITCH}
                    r={level > 0 ? 1.35 : 0.95}
                    fill={level > 0 ? '#ffbd70' : '#ffffff'}
                    opacity={level > 0 ? level : 0.08}
                  />
                )
              })}
            </g>
            <path d="M50 55 Q 62 51 76 51.5" fill="none" stroke="#fff" strokeOpacity="0.22" strokeWidth="2.4" strokeLinecap="round" />
          </g>
        </g>

        <Prop mood={mood} ids={ids} />
        <Hand at={left} fill={`url(#${ids.hand})`} side="l" className={mood === 'celebrate' ? 'pal-wave-l' : undefined} />
        <Hand
          at={right}
          fill={`url(#${ids.hand})`}
          side="r"
          className={cn(
            mood === 'celebrate' && 'pal-wave-r',
            mood === 'count' && 'pal-tap',
            mood === 'write' && 'pal-pen',
            mood === 'search' && 'pal-lens',
          )}
        />
        {mood === 'write' && <Pen />}
      </g>

      {mood === 'sleep' && (
        <g fill="#5a6878" fontFamily="Geologica Variable, system-ui, sans-serif" fontWeight="700">
          <text className="pal-z" x="114" y="36" fontSize="19">
            z
          </text>
          <text className="pal-z pal-z2" x="130" y="20" fontSize="13">
            z
          </text>
        </g>
      )}
      {mood === 'celebrate' && (
        <g>
          {[
            [30, 30, '#7c5cff', 0],
            [128, 24, '#2e90fa', 1],
            [14, 82, '#e2b203', 2],
            [148, 88, '#ff8a1f', 3],
            [50, 12, '#ff8a1f', 4],
            [112, 8, '#e2b203', 5],
          ].map(([x, y, color, i]) => (
            <rect
              key={i as number}
              className="pal-confetti"
              style={{ animationDelay: `${(i as number) * -0.37}s`, transformOrigin: `${x}px ${y}px` }}
              x={(x as number) - 2.5}
              y={(y as number) - 1.4}
              width="5"
              height="2.8"
              rx="1"
              fill={color as string}
            />
          ))}
        </g>
      )}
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
