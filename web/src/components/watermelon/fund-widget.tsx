// Fund Widget, after Watermelon UI (MIT, registry.watermelon.sh/r/fund-widget), reworked as a
// stack of cards you flick up and down (or step through with the dots and the arrow keys):
// the report's three scenarios. Each card tilts away in 3D and blurs as it leaves.

import {
  motion,
  MotionConfig,
  useMotionTemplate,
  useMotionValue,
  useReducedMotion,
  useTransform,
  type MotionValue,
  type PanInfo,
} from 'motion/react'
import { useEffect, type KeyboardEvent, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface FundItem {
  id: string
  /** The dot's name for screen readers. */
  label: string
  content: ReactNode
}

const DRAG_BUFFER = 36

function FundCard({ index, height, y, children }: { index: number; height: number; y: MotionValue<number>; children: ReactNode }) {
  const offset = index * height
  const rotateX = useTransform(y, [-(offset + height), -offset, -(offset - height)], [-24, 0, 24], { clamp: true })
  const dead = height * 0.25
  const blur = useTransform(
    y,
    [-(offset + height), -(offset + dead), -offset, -(offset - dead), -(offset - height)],
    [8, 0, 0, 0, 8],
    { clamp: true },
  )
  const filter = useMotionTemplate`blur(${blur}px)`
  return (
    <motion.div className="flex flex-col transform-3d" style={{ height, rotateX, filter, transformPerspective: 900 }}>
      {children}
    </motion.div>
  )
}

export function FundWidget({
  items,
  index,
  onIndexChange,
  height,
  label,
  tone = 'dark',
  className,
}: {
  items: FundItem[]
  index: number
  onIndexChange: (index: number) => void
  /** The height of one card, in pixels. */
  height: number
  label: string
  tone?: 'light' | 'dark'
  className?: string
}) {
  const still = useReducedMotion()
  const y = useMotionValue(-(index * height))
  const dark = tone === 'dark'

  useEffect(() => {
    // Keeps the stack in place when the card height changes with the screen.
    y.set(-(index * height))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [height])

  const onDragEnd = (_: unknown, info: PanInfo) => {
    if (info.offset.y < -DRAG_BUFFER || info.velocity.y < -400) onIndexChange(Math.min(index + 1, items.length - 1))
    else if (info.offset.y > DRAG_BUFFER || info.velocity.y > 400) onIndexChange(Math.max(index - 1, 0))
  }

  const onKey = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowRight') onIndexChange(Math.min(index + 1, items.length - 1))
    else if (event.key === 'ArrowUp' || event.key === 'ArrowLeft') onIndexChange(Math.max(index - 1, 0))
    else return
    event.preventDefault()
  }

  return (
    <MotionConfig transition={still ? { duration: 0 } : { type: 'spring', stiffness: 300, damping: 40 }}>
      <div
        role="group"
        aria-roledescription="carousel"
        aria-label={label}
        tabIndex={0}
        onKeyDown={onKey}
        className={cn('relative overflow-hidden rounded-2xl outline-offset-4 perspective-[900px]', className)}
        style={{ height }}
      >
        <motion.div
          drag="y"
          dragConstraints={{ top: -((items.length - 1) * height), bottom: 0 }}
          dragElastic={0.12}
          style={{ y }}
          onDragEnd={onDragEnd}
          animate={{ y: -(index * height) }}
          className="flex cursor-grab touch-pan-x flex-col transform-3d active:cursor-grabbing"
        >
          {items.map((item, i) => (
            <FundCard key={item.id} index={i} height={height} y={y}>
              <div aria-hidden={i !== index} className="h-full pr-8">
                {item.content}
              </div>
            </FundCard>
          ))}
        </motion.div>

        <div className="absolute right-0 top-1/2 z-10 flex -translate-y-1/2 flex-col">
          {items.map((item, i) => (
            <button
              key={item.id}
              type="button"
              aria-label={item.label}
              aria-current={i === index}
              onClick={() => onIndexChange(i)}
              className="grid w-6 place-items-center py-1"
            >
              <motion.span
                animate={{
                  height: i === index ? 34 : 9,
                  backgroundColor:
                    i === index ? (dark ? '#ffffff' : '#0d1b2a') : dark ? 'rgba(255,255,255,0.22)' : 'rgba(13,27,42,0.16)',
                }}
                transition={{ duration: still ? 0 : 0.3 }}
                className="block w-[7px] rounded-full"
              />
            </button>
          ))}
        </div>
      </div>
    </MotionConfig>
  )
}
