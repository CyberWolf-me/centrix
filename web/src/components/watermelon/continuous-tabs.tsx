// Watermelon UI "continuous-tabs" (MIT), restyled to Centrix's tokens and made controlled:
// button-like tabs with a sliding ink pill.

import { LayoutGroup, motion } from 'motion/react'
import { useId } from 'react'
import { cn } from '@/lib/utils'

export interface ContinuousTab {
  id: string
  label: string
  /** Read by screen readers and shown as a tooltip when the label is short. */
  title?: string
  lang?: string
}

export function ContinuousTabs({
  tabs,
  value,
  onChange,
  label,
  size = 'md',
  className,
}: {
  tabs: ContinuousTab[]
  value: string
  onChange: (id: string) => void
  label: string
  size?: 'sm' | 'md'
  className?: string
}) {
  const group = useId()
  return (
    <LayoutGroup id={group}>
      <div
        role="radiogroup"
        aria-label={label}
        className={cn(
          'relative inline-flex items-center gap-0.5 rounded-full border border-line bg-white/85 p-1 backdrop-blur',
          'shadow-[inset_0_-2px_4px_rgb(13_27_42/0.05),inset_0_1px_0_rgb(255_255_255/0.9),0_4px_12px_rgb(13_27_42/0.04)]',
          className,
        )}
      >
        {tabs.map((tab) => {
          const active = value === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              role="radio"
              aria-checked={active}
              aria-label={tab.title}
              title={tab.title}
              lang={tab.lang}
              onClick={() => onChange(tab.id)}
              className={cn(
                'relative rounded-full outline-none focus-visible:ring-2 focus-visible:ring-brand',
                size === 'sm' ? 'px-2.5 py-1 text-[0.8rem]' : 'px-3.5 py-1.5 text-[0.88rem]',
              )}
            >
              {active && (
                <motion.span
                  layoutId="pill"
                  transition={{ type: 'spring', stiffness: 380, damping: 30, mass: 0.9 }}
                  className="absolute inset-0 rounded-full bg-ink shadow-[0_1px_2px_rgb(13_27_42/0.3)]"
                />
              )}
              <span
                className={cn(
                  'relative z-10 font-semibold transition-colors duration-200',
                  active ? 'text-white' : 'text-quiet hover:text-ink',
                )}
              >
                {tab.label}
              </span>
            </button>
          )
        })}
      </div>
    </LayoutGroup>
  )
}
