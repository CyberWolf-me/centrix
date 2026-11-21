// Hold to approve: the one deliberate gesture of the product. The pill fills from the left while
// the pointer (or Space / Enter) is held; letting go early cancels and the fill runs back. With
// reduced motion, or when a screen reader "clicks" it, it is two plain presses: approve, confirm.

import { animate, motion, useMotionValue, useReducedMotion, useTransform } from 'motion/react'
import { useEffect, useId, useRef, useState } from 'react'
import { Check } from 'lucide-react'
import { cn } from '@/lib/utils'

type Phase = 'rest' | 'holding' | 'confirm' | 'done'

export function HoldButton({
  label,
  holdingLabel,
  doneLabel,
  confirmLabel,
  cancelledLabel,
  hint,
  onApprove,
  duration = 1100,
  disabled = false,
  className,
}: {
  label: string
  /** Shown (and announced) while the hold is filling. */
  holdingLabel: string
  doneLabel: string
  /** The second press, when holding is not available. */
  confirmLabel: string
  cancelledLabel: string
  /** For screen readers: how the button works. */
  hint: string
  onApprove: () => void
  /** ms the hold takes. */
  duration?: number
  disabled?: boolean
  className?: string
}) {
  const still = useReducedMotion() ?? false
  const hintId = useId()
  const progress = useMotionValue(0)
  const ring = useTransform(progress, [0, 1], [0, 1])
  const [phase, setPhase] = useState<Phase>('rest')
  const [announce, setAnnounce] = useState('')
  const now = useRef<Phase>('rest')
  const run = useRef<ReturnType<typeof animate> | null>(null)
  const touched = useRef(0)
  const confirmTimer = useRef(0)
  const fire = useRef(onApprove)
  useEffect(() => {
    fire.current = onApprove
  })
  useEffect(
    () => () => {
      run.current?.stop()
      window.clearTimeout(confirmTimer.current)
    },
    [],
  )

  const go = (next: Phase, say = '') => {
    now.current = next
    setPhase(next)
    setAnnounce(say)
  }

  const finish = () => {
    go('done', doneLabel)
    progress.set(1)
    fire.current()
  }

  const start = () => {
    if (disabled || now.current === 'holding' || now.current === 'done') return
    touched.current = Date.now()
    window.clearTimeout(confirmTimer.current)
    go('holding', holdingLabel)
    run.current?.stop()
    run.current = animate(progress, 1, {
      duration: (duration / 1000) * (1 - progress.get()),
      ease: 'linear',
      onComplete: () => {
        if (now.current === 'holding') finish()
      },
    })
  }

  const cancel = () => {
    if (now.current !== 'holding') return
    touched.current = Date.now()
    go('rest', cancelledLabel)
    run.current?.stop()
    run.current = animate(progress, 0, { duration: 0.28, ease: 'easeOut' })
  }

  // Two presses instead of a hold: reduced motion, and clicks that came from neither a pointer
  // nor a held key (a screen reader's activation).
  const press = () => {
    if (disabled || now.current === 'done') return
    if (now.current === 'confirm') {
      window.clearTimeout(confirmTimer.current)
      finish()
      return
    }
    go('confirm', confirmLabel)
    confirmTimer.current = window.setTimeout(() => {
      if (now.current === 'confirm') go('rest', cancelledLabel)
    }, 6000)
  }

  const isKey = (key: string) => key === ' ' || key === 'Enter'
  const text = phase === 'holding' ? holdingLabel : phase === 'done' ? doneLabel : phase === 'confirm' ? confirmLabel : label

  return (
    <>
      <button
        type="button"
        disabled={disabled}
        aria-describedby={hintId}
        data-phase={phase}
        onPointerDown={(event) => {
          if (still || event.button !== 0) return
          event.currentTarget.setPointerCapture(event.pointerId)
          start()
        }}
        onPointerUp={cancel}
        onPointerCancel={cancel}
        onLostPointerCapture={cancel}
        onKeyDown={(event) => {
          if (event.key === 'Escape' && now.current === 'confirm') go('rest', cancelledLabel)
          if (still || !isKey(event.key)) return
          event.preventDefault()
          if (!event.repeat) start()
        }}
        onKeyUp={(event) => {
          if (still || !isKey(event.key)) return
          event.preventDefault()
          cancel()
        }}
        onBlur={cancel}
        onClick={() => {
          if (still || Date.now() - touched.current > 700) press()
        }}
        onContextMenu={(event) => event.preventDefault()}
        style={{ WebkitTouchCallout: 'none' }}
        className={cn(
          'relative isolate inline-flex h-11 shrink-0 touch-none items-center justify-center gap-2 overflow-hidden rounded-full bg-brand pr-5 pl-3.5 text-[0.9rem] font-semibold text-on-brand shadow-cta transition-transform duration-200 select-none',
          'hover:bg-brand-hover active:scale-[0.985] disabled:opacity-60',
          phase === 'confirm' && 'ring-2 ring-brand-strong ring-offset-2 ring-offset-white',
          className,
        )}
      >
        <motion.span aria-hidden="true" className="absolute inset-0 -z-10 origin-left bg-brand-strong/40" style={{ scaleX: progress }} />
        <span aria-hidden="true" className="relative grid size-6 shrink-0 place-items-center">
          <svg viewBox="0 0 24 24" className="absolute inset-0 -rotate-90">
            <circle cx="12" cy="12" r="9.5" fill="none" stroke="var(--color-ink)" strokeOpacity="0.2" strokeWidth="2" />
            <motion.circle
              cx="12"
              cy="12"
              r="9.5"
              fill="none"
              stroke="var(--color-ink)"
              strokeWidth="2"
              strokeLinecap="round"
              style={{ pathLength: ring }}
            />
          </svg>
          {phase === 'done' ? <Check className="size-3.5" strokeWidth={3} /> : <span className="size-1.5 rounded-full bg-ink" />}
        </span>
        <span className="whitespace-nowrap">{text}</span>
      </button>
      <span id={hintId} className="sr-only">
        {hint}
      </span>
      <span role="status" aria-live="polite" className="sr-only">
        {announce}
      </span>
    </>
  )
}
