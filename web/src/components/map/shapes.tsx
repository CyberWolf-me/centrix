// The map's marks, drawn once: competitors as red shapes (one shape per category), anchors as
// small ink badges with a letter. The same drawings serve the map (canvas images) and the
// legend (SVG), so the two always match.

import type { MapShape } from '@/lib/api'

export const LOSS = '#e5484d'
export const INK = '#0d1b2a'
export const BRAND = '#1463ff'
export const BRAND_INK = '#0a47c2'
export const BRAND_DEEP = '#0a2463'
export const TEAL = '#0e9f9a'
export const VIOLET = '#7c5cff'

export const SHAPES: MapShape[] = ['circle', 'square', 'triangle', 'diamond']

/** The outline of a shape inside a box of side `s` (centre at s/2), as SVG path data. */
export function shapePath(shape: MapShape, s: number): string {
  const c = s / 2
  const r = s * 0.36
  switch (shape) {
    case 'square': {
      const h = r * 0.88
      return `M${c - h} ${c - h}H${c + h}V${c + h}H${c - h}Z`
    }
    case 'triangle': {
      const h = r * 1.12
      return `M${c} ${c - h}L${c + h * 0.95} ${c + h * 0.7}H${c - h * 0.95}Z`
    }
    case 'diamond': {
      const h = r * 1.15
      return `M${c} ${c - h}L${c + h} ${c}L${c} ${c + h}L${c - h} ${c}Z`
    }
    default:
      return `M${c - r} ${c}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`
  }
}

const RATIO = 2

/** A canvas image for MapLibre's addImage: { width, height, data } at pixel ratio 2. */
function draw(size: number, paint: (ctx: CanvasRenderingContext2D, s: number) => void) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size * RATIO
  const ctx = canvas.getContext('2d')
  if (!ctx) return null
  ctx.scale(RATIO, RATIO)
  paint(ctx, size)
  const data = ctx.getImageData(0, 0, size * RATIO, size * RATIO)
  return { width: data.width, height: data.height, data: new Uint8Array(data.data.buffer) }
}

export function rivalImage(shape: MapShape, color = LOSS) {
  return draw(22, (ctx, s) => {
    const path = new Path2D(shapePath(shape, s))
    ctx.lineJoin = 'round'
    ctx.fillStyle = color
    ctx.shadowColor = 'rgba(13,27,42,0.25)'
    ctx.shadowBlur = 2
    ctx.shadowOffsetY = 0.5
    // A dark hairline outside the white ring keeps the shape clear on the orange heat field.
    ctx.lineWidth = 3.8
    ctx.strokeStyle = 'rgba(13,27,42,0.45)'
    ctx.stroke(path)
    ctx.shadowColor = 'transparent'
    ctx.lineWidth = 2.6
    ctx.strokeStyle = '#ffffff'
    ctx.stroke(path)
    ctx.fill(path)
  })
}

export function anchorImage(letter: string) {
  return draw(20, (ctx, s) => {
    const r = 4.5
    const p = 1.5
    ctx.beginPath()
    ctx.roundRect(p, p, s - 2 * p, s - 2 * p, r)
    ctx.fillStyle = INK
    ctx.strokeStyle = '#ffffff'
    ctx.lineWidth = 1.5
    ctx.shadowColor = 'rgba(13,27,42,0.22)'
    ctx.shadowBlur = 2
    ctx.fill()
    ctx.shadowColor = 'transparent'
    ctx.stroke()
    ctx.fillStyle = '#ffffff'
    ctx.font = `700 ${letter === '+' ? 13 : 10.5}px "Golos Text Variable", "Segoe UI", system-ui, sans-serif`
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(letter, s / 2, s / 2 + (letter === '+' ? 0 : 0.5))
  })
}

/** A competitor's shape for the legend and lists. */
export function ShapeIcon({ shape = 'circle', size = 14, color = LOSS }: { shape?: MapShape; size?: number; color?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 22 22" aria-hidden="true" className="shrink-0">
      <path d={shapePath(shape, 22)} fill={color} stroke="#fff" strokeWidth={2.2} strokeLinejoin="round" />
    </svg>
  )
}

/** An anchor's letter badge for the legend and lists. */
export function AnchorBadge({ letter, size = 16 }: { letter: string; size?: number }) {
  return (
    <span
      aria-hidden="true"
      className="inline-grid shrink-0 place-items-center rounded-[5px] bg-ink font-bold leading-none text-white"
      style={{ width: size, height: size, fontSize: letter === '+' ? size * 0.72 : size * 0.56 }}
    >
      {letter}
    </span>
  )
}

/** The hexagon colour ramp: residents, light to dark brand. */
export const HEX_RAMP: [number, string][] = [
  [0, 'rgba(255,246,236,0)'],
  [0.06, '#e8f0ff'],
  [0.35, '#cfdfff'],
  [0.7, '#a9c8ff'],
  [1, '#7aa9ff'],
]
