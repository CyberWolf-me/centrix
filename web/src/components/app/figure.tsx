import { useEffect, useRef, useState } from 'react'
import type { Lang } from '@/lib/api'
import { compactParts, money, number } from '@/lib/format'
import { cn } from '@/lib/utils'

const prefersStill = () =>
  typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** A value that glides to each new target instead of jumping, so a change is seen. */
export function useGlide(target: number, duration = 650): number {
  const [shown, setShown] = useState(target)
  const from = useRef(target)
  const frame = useRef(0)

  useEffect(() => {
    if (prefersStill() || from.current === target) {
      from.current = target
      setShown(target)
      return
    }
    const start = performance.now()
    const origin = from.current
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - progress, 4)
      const value = origin + (target - origin) * eased
      from.current = value
      setShown(value)
      if (progress < 1) frame.current = requestAnimationFrame(tick)
    }
    frame.current = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame.current)
  }, [target, duration])

  return shown
}

interface FigureProps {
  value: number
  lang: Lang
  /** `compact`: 30,7 mln so'm. `full`: 30 720 000 so'm. `plain`: a bare count. */
  form?: 'compact' | 'full' | 'plain'
  decimals?: number
  className?: string
  unitClassName?: string
}

/** A figure in the display face. The unit sits beside it, smaller and quieter. */
export function Figure({ value, lang, form = 'compact', decimals = 0, className, unitClassName }: FigureProps) {
  const shown = useGlide(value)
  if (form === 'plain') {
    return <span className={cn('num', className)}>{number(shown, decimals)}</span>
  }
  if (form === 'full') {
    return <span className={cn('num', className)}>{money(shown, lang)}</span>
  }
  // Decide the scale from the target, so the unit does not flicker while counting.
  const target = compactParts(value, lang)
  const scale = value === 0 ? 1 : value / Number(target.text.replace(/ /g, '').replace(',', '.').replace('−', '-'))
  const digits = target.text.split(/[.,]/)[1]?.length ?? 0
  const text = Number.isFinite(scale) && scale !== 0 ? number(shown / scale, digits) : target.text
  return (
    <span className={cn('num whitespace-nowrap', className)}>
      {text}
      <span className={cn('ml-[0.3em] text-[0.5em] font-medium tracking-normal opacity-70', unitClassName)}>
        {target.unit}
      </span>
    </span>
  )
}
