// A small drawing of what is around the owner's spot, from the site facts the server sends:
// competitors as red shapes (one shape per kind), places that bring customers as small ink dots,
// the walking circle, and the spot itself. Positions are the places' real coordinates; the
// hexagons behind are only paper.

import { useId } from 'react'
import type { Site, SitePlace } from '@/lib/api'
import { cn } from '@/lib/utils'

export const SHAPES = ['circle', 'square', 'triangle', 'diamond'] as const
export type Shape = (typeof SHAPES)[number]

/** The server's shape for a kind of competitor (the same as on the map), else one by its place in the list. */
export function shapeOf(category: string, categories: { key: string; shape?: Shape }[]): Shape {
  const index = categories.findIndex((item) => item.key === category)
  return categories[index]?.shape ?? SHAPES[Math.max(0, index) % SHAPES.length]
}

export function ShapeMark({ shape, x, y, r, className }: { shape: Shape; x: number; y: number; r: number; className?: string }) {
  if (shape === 'square') return <rect x={x - r * 0.85} y={y - r * 0.85} width={r * 1.7} height={r * 1.7} rx={r * 0.25} className={className} />
  if (shape === 'triangle')
    return <path d={`M${x},${y - r * 1.1} L${x + r},${y + r * 0.75} L${x - r},${y + r * 0.75} Z`} strokeLinejoin="round" className={className} />
  if (shape === 'diamond') return <path d={`M${x},${y - r * 1.15} L${x + r * 1.05},${y} L${x},${y + r * 1.15} L${x - r * 1.05},${y} Z`} className={className} />
  return <circle cx={x} cy={y} r={r} className={className} />
}

/** A legend swatch: the same shape, drawn alone. */
export function ShapeSwatch({ shape, className }: { shape: Shape; className?: string }) {
  return (
    <svg viewBox="0 0 12 12" className={cn('size-3 shrink-0', className)} aria-hidden="true">
      <ShapeMark shape={shape} x={6} y={6.3} r={4.4} className="fill-loss stroke-white" />
    </svg>
  )
}

export function SiteSketch({ site, size = 280, className, label }: { site: Site; size?: number; className?: string; label: string }) {
  const id = useId().replace(/:/g, '')
  const point = site.point
  if (!point) return null
  const half = size / 2
  // The walking circle fills most of the drawing.
  const metres = site.radius
  const scale = (half * 0.84) / metres
  const cos = Math.cos((point.lat * Math.PI) / 180)
  const place = (p: SitePlace) => {
    const dx = (p.lon - point.lon) * 111_320 * cos * scale
    const dy = -(p.lat - point.lat) * 110_540 * scale
    return { x: half + dx, y: half + dy }
  }
  const categories = site.competitors?.categories ?? []
  const rivals = site.competitors?.items ?? []
  const helpers = site.complements?.nearest ?? []
  const hex = 13

  return (
    <svg viewBox={`0 0 ${size} ${size}`} role="img" aria-label={label} className={cn('block h-auto w-full', className)}>
      <defs>
        <pattern id={`hex-${id}`} width={hex * Math.sqrt(3)} height={hex * 3} patternUnits="userSpaceOnUse">
          <path
            d={`M${(hex * Math.sqrt(3)) / 2},0 l${(hex * Math.sqrt(3)) / 2},${hex / 2} v${hex} l${-(hex * Math.sqrt(3)) / 2},${hex / 2} l${-(hex * Math.sqrt(3)) / 2},${-hex / 2} v${-hex} Z M${(hex * Math.sqrt(3)) / 2},${hex * 2} v${hex}`}
            fill="none"
            stroke="#1463ff"
            strokeOpacity="0.22"
            strokeWidth="1"
          />
        </pattern>
        <radialGradient id={`fade-${id}`}>
          <stop offset="0.55" stopColor="#fff" stopOpacity="0" />
          <stop offset="1" stopColor="#fff" stopOpacity="1" />
        </radialGradient>
      </defs>
      <rect width={size} height={size} fill="#f7f9fb" />
      <circle cx={half} cy={half} r={half * 0.84} fill="#e8f0ff" fillOpacity="0.7" />
      <rect width={size} height={size} fill={`url(#hex-${id})`} />
      <rect width={size} height={size} fill={`url(#fade-${id})`} />
      <circle cx={half} cy={half} r={half * 0.84} fill="none" stroke="#0d1b2a" strokeOpacity="0.35" strokeDasharray="3 4" />
      <circle cx={half} cy={half} r={half * 0.42} fill="none" stroke="#0d1b2a" strokeOpacity="0.16" strokeDasharray="2 4" />

      {helpers.map((p, i) => {
        const at = place(p)
        return <circle key={`h${i}`} cx={at.x} cy={at.y} r={2.6} fill="#0d1b2a" fillOpacity="0.55" />
      })}
      {rivals.map((p, i) => {
        const at = place(p)
        if (at.x < 0 || at.y < 0 || at.x > size || at.y > size) return null
        return (
          <ShapeMark
            key={`r${i}`}
            shape={shapeOf(p.category, categories)}
            x={at.x}
            y={at.y}
            r={5.2}
            className="fill-loss stroke-white [stroke-width:1.6]"
          />
        )
      })}

      <circle cx={half} cy={half} r={15} fill="#1463ff" fillOpacity="0.18" className="motion-safe:animate-ping [transform-box:fill-box] [transform-origin:center]" />
      <circle cx={half} cy={half} r={10} fill="#1463ff" fillOpacity="0.3" />
      <path
        d={`M${half},${half + 2} c-1,-4 -7,-7.5 -7,-12.5 a7,7 0 1 1 14,0 c0,5 -6,8.5 -7,12.5 Z`}
        fill="#0d1b2a"
        stroke="#fff"
        strokeWidth="1.6"
      />
      <circle cx={half} cy={half - 10.5} r={2.6} fill="#1463ff" />
    </svg>
  )
}
