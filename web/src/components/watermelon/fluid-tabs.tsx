// Watermelon UI "fluid-tabs" (MIT), restyled to Centrix's tokens and made controlled:
// a spring-animated floating pill with a short blur as the label settles.

import { LayoutGroup, motion } from 'motion/react'
import { useId, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface FluidTab {
  id: string
  label: string
  icon?: ReactNode
}

export function FluidTabs({
  tabs,
  value,
  onChange,
  label,
  className,
}: {
  tabs: FluidTab[]
  value: string
  onChange: (id: string) => void
  label: string
  className?: string
}) {
  const group = useId()
  return (
    <LayoutGroup id={group}>
      <div
        role="tablist"
        aria-label={label}
        className={cn('relative flex items-center gap-1 rounded-full bg-ink/[0.05] p-1', className)}
      >
        {tabs.map((tab) => {
          const active = value === tab.id
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => onChange(tab.id)}
              className="group relative min-w-0 flex-1 rounded-full px-2 py-2 outline-none focus-visible:ring-2 focus-visible:ring-brand sm:flex-none sm:px-4"
            >
              {active && (
                <motion.span
                  layoutId="pill"
                  transition={{ type: 'spring', stiffness: 280, damping: 25, mass: 0.8 }}
                  className="absolute inset-0 rounded-full border border-white bg-white shadow-[0_1px_2px_rgb(13_27_42/0.08),0_4px_10px_-4px_rgb(13_27_42/0.18)]"
                />
              )}
              <motion.span
                animate={{ filter: active ? ['blur(0px)', 'blur(3px)', 'blur(0px)'] : 'blur(0px)' }}
                transition={{ duration: 0.3, ease: 'easeOut' }}
                className={cn(
                  'relative z-10 flex items-center justify-center gap-1.5 text-[0.88rem] whitespace-nowrap transition-colors duration-200',
                  active ? 'font-semibold text-ink' : 'font-medium text-quiet group-hover:text-ink',
                )}
              >
                {tab.icon && (
                  <motion.span
                    animate={{ scale: active ? 1.06 : 1 }}
                    transition={{ type: 'spring', stiffness: 300, damping: 15 }}
                    className={cn('hidden shrink-0 min-[400px]:flex sm:flex', active ? 'text-brand-ink' : 'text-quiet')}
                  >
                    {tab.icon}
                  </motion.span>
                )}
                <span className="truncate">{tab.label}</span>
              </motion.span>
            </button>
          )
        })}
      </div>
    </LayoutGroup>
  )
}
