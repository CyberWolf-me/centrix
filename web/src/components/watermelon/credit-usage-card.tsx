// Credit Usage Card, after Watermelon UI (MIT, registry.watermelon.sh/r/credit-usage-card): its
// row of thin ticks that fill up to a value, reworked as a meter with zones. Ticks up to the
// value are solid in their zone's colour, the rest are faint, and a taller ink tick marks the value.

import { motion, useReducedMotion } from 'motion/react'
import { cn } from '@/lib/utils'

export interface TickZone {
  /** Ticks below this value belong to the zone. */
  until: number
  /** Solid and faint background classes. */
  solid: string
  faint: string
}

export function TickMeter({
  max,
  value,
  zones,
  ticks = 44,
  tone = 'light',
  className,
}: {
  max: number
  value: number
  zones: TickZone[]
  ticks?: number
  tone?: 'light' | 'dark'
  className?: string
}) {
  const still = useReducedMotion()
  const marker = Math.min(ticks - 1, Math.max(0, Math.round((value / max) * ticks - 0.5)))
  return (
    <div className={cn('flex h-9 items-end gap-[3px]', className)} aria-hidden="true">
      {Array.from({ length: ticks }, (_, index) => {
        const at = ((index + 0.5) / ticks) * max
        const zone = zones.find((item) => at < item.until) ?? zones[zones.length - 1]
        const filled = index <= marker
        const here = index === marker
        return (
          <motion.span
            key={index}
            initial={still ? false : { scaleY: 0.2, opacity: 0 }}
            animate={{ scaleY: 1, opacity: 1 }}
            transition={{ delay: still ? 0 : index * 0.012, duration: 0.35 }}
            className={cn(
              'flex-1 origin-bottom rounded-full transition-colors duration-500',
              here ? cn('h-full', tone === 'dark' ? 'bg-white' : 'bg-ink') : filled ? cn('h-[62%]', zone.solid) : cn('h-[62%]', zone.faint),
            )}
          />
        )
      })}
    </div>
  )
}
