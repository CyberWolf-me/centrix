// Run Action Button, after Watermelon UI (MIT, registry.watermelon.sh/r/run-action-button): a
// button that says what it is doing while it works, letter by letter, then confirms. Here it
// prints and downloads the plan's PDF.

import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { Check, LoaderCircle, TriangleAlert } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

function AnimatedText({ text, still }: { text: string; still: boolean }) {
  if (still) return <span>{text}</span>
  return (
    <span className="inline-flex" aria-hidden="true">
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span key={text} className="inline-flex whitespace-pre">
          {text.split('').map((char, i) => (
            <motion.span
              key={i}
              initial={{ y: 8, opacity: 0, filter: 'blur(2px)' }}
              animate={{ y: 0, opacity: 1, filter: 'blur(0px)' }}
              exit={{ y: -8, opacity: 0, filter: 'blur(2px)' }}
              transition={{ type: 'spring', stiffness: 260, damping: 18, delay: i * 0.012 }}
              className="inline-block"
            >
              {char}
            </motion.span>
          ))}
        </motion.span>
      </AnimatePresence>
    </span>
  )
}

type State = 'idle' | 'running' | 'done' | 'failed'

export function RunActionButton({
  label,
  steps,
  doneLabel,
  failedLabel,
  icon,
  onRun,
  className,
}: {
  label: string
  /** Shown one after another while the work runs. */
  steps: string[]
  doneLabel: string
  failedLabel: string
  icon: ReactNode
  onRun: () => Promise<void>
  className?: string
}) {
  const still = useReducedMotion() ?? false
  const [state, setState] = useState<State>('idle')
  const [step, setStep] = useState(0)
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)

  useEffect(() => {
    if (state !== 'running') return
    const tick = setInterval(() => setStep((current) => Math.min(current + 1, steps.length - 1)), 1600)
    return () => clearInterval(tick)
  }, [state, steps.length])
  useEffect(() => () => clearTimeout(timer.current), [])

  const run = async () => {
    if (state === 'running') return
    setStep(0)
    setState('running')
    try {
      await onRun()
      setState('done')
    } catch {
      setState('failed')
    }
    timer.current = setTimeout(() => setState('idle'), 3200)
  }

  const text = state === 'running' ? steps[step] : state === 'done' ? doneLabel : state === 'failed' ? failedLabel : label
  return (
    <motion.button
      type="button"
      layout
      onClick={() => void run()}
      aria-busy={state === 'running'}
      aria-label={text}
      className={cn(
        'inline-flex h-12 items-center justify-center gap-2.5 overflow-hidden rounded-full px-6 font-heading text-[0.92rem] font-semibold transition-colors',
        state === 'done' ? 'bg-profit text-white' : state === 'failed' ? 'bg-loss-wash text-loss' : 'bg-ink text-white hover:bg-ink-soft',
        className,
      )}
    >
      <span className="grid size-5 place-items-center [&_svg]:size-[1.1rem]">
        {state === 'running' ? (
          <LoaderCircle className="animate-spin" aria-hidden="true" />
        ) : state === 'done' ? (
          <Check aria-hidden="true" />
        ) : state === 'failed' ? (
          <TriangleAlert aria-hidden="true" />
        ) : (
          icon
        )}
      </span>
      <AnimatedText text={text} still={still} />
      <span aria-live="polite" className="sr-only">
        {state === 'idle' ? '' : text}
      </span>
    </motion.button>
  )
}
