import { useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Centrix, type CentrixMood } from '@/components/brand/centrix'
import { count } from '@/lib/format'
import { cn } from '@/lib/utils'
import { useGlide } from './figure'

/*
  The one picture the whole product hangs on: a line of customers per day.
  Left of the first mark the business loses money, between the marks it earns but
  cannot repay the loan, right of them it is safe. Centrix stands on the owner's expected
  day and can be walked along the line; the two hollow dots are the bad and the good day.
*/

export type ScaleZone = 'loss' | 'caution' | 'profit'

interface ScaleProps {
  breakEven: number | null
  breakEvenWithLoan: number | null
  bad: number
  expected: number
  good: number
  tone?: 'light' | 'dark'
  /** When given, Centrix can be dragged or moved with the arrow keys. */
  onExpected?: (value: number) => void
  className?: string
}

function ceiling(value: number): number {
  const step = value <= 40 ? 5 : value <= 120 ? 10 : value <= 400 ? 25 : value <= 1200 ? 100 : 250
  return Math.max(step * 2, Math.ceil((value * 1.12) / step) * step)
}

/** Which stretch of the line a number of customers falls in. */
export function zoneOf(customers: number, breakEven: number | null, breakEvenWithLoan: number | null): ScaleZone {
  if (breakEven === null || customers < breakEven) return 'loss'
  if (breakEvenWithLoan !== null && breakEvenWithLoan > breakEven + 0.05 && customers < breakEvenWithLoan)
    return 'caution'
  return 'profit'
}

/** Places a label so that it never runs off either end of the line. */
const anchored = (share: number) => ({
  left: `${share * 100}%`,
  transform: `translateX(-${share * 100}%)`,
})

const EASE = 'ease-[cubic-bezier(.2,.8,.2,1)]'
// Centrix sits on the middle of the line.
const BODY = 46

export function Scale({
  breakEven,
  breakEvenWithLoan,
  bad,
  expected,
  good,
  tone = 'light',
  onExpected,
  className,
}: ScaleProps) {
  const { t } = useTranslation()
  const track = useRef<HTMLDivElement>(null)
  const [dragMax, setDragMax] = useState<number | null>(null)

  const hasLoanMark = breakEven !== null && breakEvenWithLoan !== null && breakEvenWithLoan > breakEven + 0.05
  const furthest = Math.max(good, expected, breakEvenWithLoan ?? 0, breakEven ?? 0)
  // While Centrix is being dragged the line must not rescale under the finger.
  const max = dragMax ?? ceiling(furthest)
  const share = (value: number) => Math.min(1, Math.max(0, value / max))

  const lossEnd = useGlide(breakEven === null ? 1 : share(breakEven), 500)
  const cautionEnd = useGlide(
    breakEven === null ? 1 : share(hasLoanMark ? (breakEvenWithLoan as number) : breakEven),
    500,
  )
  const dark = tone === 'dark'
  const dragging = dragMax !== null

  const valueAt = (clientX: number) => {
    const box = track.current?.getBoundingClientRect()
    if (!box) return expected
    const raw = ((clientX - box.left) / box.width) * max
    return Math.round(Math.min(max, Math.max(1, raw)))
  }

  const startDrag = (event: PointerEvent<HTMLButtonElement>) => {
    if (!onExpected) return
    event.currentTarget.setPointerCapture(event.pointerId)
    setDragMax(max)
  }
  const drag = (event: PointerEvent<HTMLButtonElement>) => {
    if (dragMax !== null && onExpected) onExpected(valueAt(event.clientX))
  }
  const endDrag = () => setDragMax(null)

  const onKey = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (!onExpected) return
    const step = event.shiftKey ? 10 : 1
    if (event.key === 'ArrowRight' || event.key === 'ArrowUp') onExpected(expected + step)
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') onExpected(Math.max(1, expected - step))
    else if (event.key === 'PageUp') onExpected(expected + 10)
    else if (event.key === 'PageDown') onExpected(Math.max(1, expected - 10))
    else return
    event.preventDefault()
  }

  const zone = zoneOf(expected, breakEven, breakEvenWithLoan)
  const mood: CentrixMood = dragging ? 'count' : zone === 'loss' ? 'think' : 'happy'

  const quiet = dark ? 'text-white/60' : 'text-quiet'
  const strong = dark ? 'text-white' : 'text-ink'
  const move = cn('transition-[left,width,transform] duration-500', EASE)
  const still = dragging ? 'duration-0' : ''

  return (
    <div className={cn('@container select-none', className)}>
      {/* The owner's three days, above the line, high enough that Centrix never covers them. */}
      <div className="relative h-[6rem]">
        <div className={cn('absolute bottom-12 whitespace-nowrap', move, still)} style={anchored(share(expected))}>
          <span className={cn('figure text-[2rem] font-semibold leading-none', strong)}>{count(expected)}</span>
          <span className={cn('ml-1.5 text-sm', quiet)}>{t('scale.expected')}</span>
        </div>
        {(
          [
            ['bad', bad],
            ['good', good],
          ] as const
        ).map(([name, value]) => (
          <div
            key={name}
            className={cn('absolute bottom-4 whitespace-nowrap text-[0.8rem]', quiet, move, still)}
            style={anchored(share(value))}
          >
            {t(`scale.${name}`)} <span className={cn('num font-semibold', strong)}>{count(value)}</span>
          </div>
        ))}
      </div>

      {/* The line itself. */}
      <div ref={track} className="relative h-5">
        <div
          className={cn(
            'absolute inset-0 flex gap-[3px] overflow-hidden rounded-full',
            dark ? 'bg-white/10' : 'bg-ink/[0.06]',
          )}
        >
          <div
            className={cn('h-full rounded-l-full', dark ? 'hatch-anor brightness-125' : 'hatch-anor')}
            style={{ width: `${lossEnd * 100}%` }}
          />
          {hasLoanMark && <div className="h-full bg-gold" style={{ width: `${(cautionEnd - lossEnd) * 100}%` }} />}
          <div className={cn('h-full flex-1 rounded-r-full', dark ? 'bg-mint-bright' : 'bg-profit')} />
        </div>

        {(
          [
            ['bad', bad],
            ['good', good],
          ] as const
        ).map(([name, value]) => (
          <span
            key={name}
            aria-hidden="true"
            className={cn(
              'absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-[2.5px] border-white bg-transparent shadow-[0_0_0_1px_rgb(13_27_42/0.14)]',
              move,
              still,
            )}
            style={{ left: `${share(value) * 100}%` }}
          />
        ))}

        <button
          type="button"
          role="slider"
          aria-label={t('scale.expectedLabel')}
          aria-valuemin={1}
          aria-valuemax={max}
          aria-valuenow={expected}
          aria-valuetext={`${count(expected)}, ${t(`scale.zone.${zone}`)}`}
          aria-readonly={!onExpected}
          tabIndex={onExpected ? 0 : -1}
          onPointerDown={startDrag}
          onPointerMove={drag}
          onPointerUp={endDrag}
          onPointerCancel={endDrag}
          onKeyDown={onKey}
          className={cn(
            'absolute top-1/2 grid -translate-x-1/2 place-items-center rounded-full outline-offset-4',
            onExpected ? 'cursor-grab touch-none active:cursor-grabbing' : 'cursor-default',
            'transition-[left] duration-500',
            EASE,
            still,
          )}
          style={{
            left: `${share(expected) * 100}%`,
            width: BODY + 8,
            height: BODY + 8,
            marginTop: -(BODY + 8) / 2,
          }}
        >
          <span
            className={cn(
              'pointer-events-none absolute inset-1 grid place-items-center rounded-full bg-white shadow-[0_6px_16px_-6px_rgb(13_27_42/0.45),0_0_0_1px_rgb(13_27_42/0.08)] transition-transform duration-200',
              dragging && 'scale-110',
            )}
          >
            <Centrix mood={mood} size={BODY - 10} look={dragging ? 'down' : 'center'} />
          </span>
        </button>
      </div>

      {/* The two thresholds, below the line. The right-hand one sits on the upper row and the
          left-hand one on the lower, so neither tick crosses the other's words. */}
      <div className="relative mt-1 h-[4.25rem]">
        {breakEven !== null && (
          <Threshold
            share={share(breakEven)}
            row={hasLoanMark ? 1 : 0}
            value={breakEven}
            label={t('scale.breakEven')}
            dark={dark}
            still={dragging}
          />
        )}
        {hasLoanMark && (
          <Threshold
            share={share(breakEvenWithLoan as number)}
            row={0}
            value={breakEvenWithLoan as number}
            label={t('scale.breakEvenWithLoan')}
            dark={dark}
            still={dragging}
          />
        )}
        {breakEven === null && (
          <p className={cn('pt-3 text-sm', dark ? 'text-pomegranate-bright' : 'text-loss')}>
            {t('scale.neverBreaksEven')}
          </p>
        )}
      </div>
      {breakEven !== null && (
        <ul className={cn('mb-4 space-y-1 text-[0.8rem] @lg:hidden', quiet)}>
          <li>
            <span className={cn('num mr-1.5 font-semibold', strong)}>{count(Math.ceil(breakEven))}</span>
            {t('scale.breakEven')}
          </li>
          {hasLoanMark && (
            <li>
              <span className={cn('num mr-1.5 font-semibold', strong)}>
                {count(Math.ceil(breakEvenWithLoan as number))}
              </span>
              {t('scale.breakEvenWithLoan')}
            </li>
          )}
        </ul>
      )}
    </div>
  )
}

function Threshold({
  share,
  row,
  value,
  label,
  dark,
  still,
}: {
  share: number
  row: 0 | 1
  value: number
  label: string
  dark: boolean
  still: boolean
}) {
  const toLeft = share > 0.62
  return (
    <div
      className={cn('absolute top-0 transition-[left] duration-500', EASE, still && 'duration-0')}
      style={{ left: `${share * 100}%` }}
    >
      <span
        className={cn('absolute left-0 top-0 w-px', dark ? 'bg-white/45' : 'bg-ink/35')}
        style={{ height: row === 0 ? '0.9rem' : '2.55rem' }}
      />
      <div
        className={cn(
          'absolute whitespace-nowrap text-[0.8rem] leading-tight',
          toLeft ? 'right-0 pr-2 text-right' : 'left-0 pl-2',
          dark ? 'text-white/65' : 'text-quiet',
        )}
        style={{ top: row === 0 ? '0.3rem' : '1.95rem' }}
      >
        <span className={cn('num mr-1.5 text-[0.95rem] font-semibold', dark ? 'text-white' : 'text-ink')}>
          {count(Math.ceil(value))}
        </span>
        <span className="hidden @lg:inline">{label}</span>
      </div>
    </div>
  )
}

/** What the three colours of the line mean, in words. */
export function ScaleLegend({ tone = 'light', withLoan }: { tone?: 'light' | 'dark'; withLoan: boolean }) {
  const { t } = useTranslation()
  const dark = tone === 'dark'
  const items = [
    ['loss', cn('hatch-anor', dark && 'brightness-125')],
    ...(withLoan ? [['caution', 'bg-gold']] : []),
    ['profit', dark ? 'bg-mint-bright' : 'bg-profit'],
  ]
  return (
    <ul className={cn('flex flex-wrap gap-x-5 gap-y-1.5 text-[0.8rem]', dark ? 'text-white/65' : 'text-quiet')}>
      {items.map(([name, swatch]) => (
        <li key={name} className="flex items-center gap-2">
          <span className={cn('h-2.5 w-5 rounded-full', swatch)} />
          {t(`scale.zone.${name}`)}
        </li>
      ))}
    </ul>
  )
}
