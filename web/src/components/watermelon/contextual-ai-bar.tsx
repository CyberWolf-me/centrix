// Contextual AI Bar, after Watermelon UI (MIT, registry.watermelon.sh/r/contextual-ai-bar),
// reworked as the "Ask Centrix" bar docked at the foot of the report: one side holds a few quick
// actions, the other a question for Centrix, and the bar morphs between them.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { ArrowUp, LayoutGrid } from 'lucide-react'
import { useRef, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface BarTool {
  key: string
  label: string
  icon: ReactNode
  onClick: () => void
}

const SPRING = { type: 'spring', stiffness: 260, damping: 24, mass: 1 } as const

export function ContextualAIBar({
  asking,
  onAskingChange,
  avatar,
  tools,
  value,
  onValueChange,
  onSubmit,
  placeholder,
  askLabel,
  toolsLabel,
  sendLabel,
  className,
}: {
  asking: boolean
  onAskingChange: (asking: boolean) => void
  /** Centrix, small: the button that turns the bar into a question. */
  avatar: ReactNode
  tools: BarTool[]
  value: string
  onValueChange: (value: string) => void
  onSubmit: (value: string) => void
  placeholder: string
  askLabel: string
  toolsLabel: string
  sendLabel: string
  className?: string
}) {
  const still = useReducedMotion()
  const spring = still ? { duration: 0 } : SPRING
  const input = useRef<HTMLInputElement>(null)

  return (
    <motion.div
      layout
      transition={spring}
      className={cn(
        'flex w-full items-center gap-1.5 rounded-full border border-line bg-white/90 p-1.5 shadow-[0_1px_2px_rgb(13_27_42/0.06),0_22px_44px_-20px_rgb(13_27_42/0.45)] backdrop-blur-md',
        className,
      )}
    >
      <motion.div layout transition={spring} className="flex shrink-0 items-center gap-0.5 rounded-full bg-frost p-1">
        <button
          type="button"
          aria-pressed={!asking}
          aria-label={toolsLabel}
          title={toolsLabel}
          onClick={() => onAskingChange(false)}
          className="relative grid size-9 place-items-center rounded-full text-ink outline-offset-2"
        >
          {!asking && (
            <motion.span layoutId="ask-bar-pill" transition={spring} className="absolute inset-0 rounded-full bg-white shadow-card" />
          )}
          <LayoutGrid className="relative size-4.5" aria-hidden="true" />
        </button>
        <button
          type="button"
          aria-pressed={asking}
          aria-label={askLabel}
          title={askLabel}
          onClick={() => {
            onAskingChange(true)
            requestAnimationFrame(() => input.current?.focus())
          }}
          className="relative grid size-9 place-items-center rounded-full outline-offset-2"
        >
          {asking && (
            <motion.span layoutId="ask-bar-pill" transition={spring} className="absolute inset-0 rounded-full bg-white shadow-card" />
          )}
          <span className="relative">{avatar}</span>
        </button>
      </motion.div>

      <AnimatePresence mode="popLayout" initial={false}>
        {asking ? (
          <motion.form
            key="ask"
            initial={{ opacity: 0, x: -12, filter: 'blur(4px)' }}
            animate={{ opacity: 1, x: 0, filter: 'blur(0px)' }}
            exit={{ opacity: 0, x: -12, filter: 'blur(4px)' }}
            transition={spring}
            onSubmit={(event) => {
              event.preventDefault()
              if (value.trim()) onSubmit(value.trim())
            }}
            className="flex min-w-0 flex-1 items-center gap-1.5 pl-1.5"
          >
            <input
              ref={input}
              value={value}
              onChange={(event) => onValueChange(event.target.value)}
              maxLength={2000}
              aria-label={askLabel}
              placeholder={placeholder}
              className="h-10 min-w-0 flex-1 bg-transparent text-[0.95rem] text-ink outline-none placeholder:text-quiet"
            />
            <motion.button
              type="submit"
              whileTap={still ? undefined : { scale: 0.92 }}
              aria-label={sendLabel}
              className={cn(
                'grid size-10 shrink-0 place-items-center rounded-full transition-colors',
                value.trim() ? 'bg-brand text-on-brand hover:bg-brand-hover' : 'bg-ink text-white hover:bg-ink-soft',
              )}
            >
              <ArrowUp className="size-4.5" aria-hidden="true" />
            </motion.button>
          </motion.form>
        ) : (
          <motion.ul
            key="tools"
            initial={{ opacity: 0, x: 18, filter: 'blur(4px)' }}
            animate={{ opacity: 1, x: 0, filter: 'blur(0px)' }}
            exit={{ opacity: 0, x: 24, filter: 'blur(4px)' }}
            transition={spring}
            className="flex min-w-0 flex-1 items-center justify-end gap-1 pr-1"
          >
            {tools.map((tool) => (
              <li key={tool.key}>
                <motion.button
                  type="button"
                  whileTap={still ? undefined : { scale: 0.92 }}
                  onClick={tool.onClick}
                  className="flex h-10 items-center gap-2 rounded-full px-3 text-[0.86rem] font-medium text-ink transition-colors hover:bg-frost [&_svg]:size-4.5 [&_svg]:text-brand-ink"
                >
                  {tool.icon}
                  <span className="hidden sm:inline">{tool.label}</span>
                  <span className="sr-only sm:hidden">{tool.label}</span>
                </motion.button>
              </li>
            ))}
          </motion.ul>
        )}
      </AnimatePresence>
    </motion.div>
  )
}
