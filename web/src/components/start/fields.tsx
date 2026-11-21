import { Minus, Plus } from 'lucide-react'
import { useId, useState, type ReactNode } from 'react'
import { number, parseNumber } from '@/lib/format'
import { cn } from '@/lib/utils'

/**
 * A large number box with a minus and a plus on either side, for thumbs as well as keyboards.
 * Thousands keep their spaces while typing.
 */
export function NumberField({
  label,
  unit,
  value,
  onChange,
  step,
  max,
  hint,
  children,
  stepLabels,
}: {
  label: string
  unit: string
  value: number
  onChange: (value: number) => void
  step: number
  max: number
  hint?: ReactNode
  children?: ReactNode
  stepLabels: { less: string; more: string }
}) {
  const id = useId()
  const [draft, setDraft] = useState<string | null>(null)
  const text = draft ?? number(value)
  const set = (next: number) => onChange(Math.max(0, Math.min(max, Math.round(next))))

  return (
    <div>
      <label htmlFor={id} className="block text-[0.95rem] font-semibold text-ink">
        {label}
      </label>
      <div className="mt-2.5 flex items-center gap-2 rounded-[1.1rem] border-2 border-line bg-white p-1.5 transition-colors focus-within:border-brand">
        <button
          type="button"
          onClick={() => set(value - step)}
          disabled={value <= 0}
          aria-label={`${stepLabels.less}: ${label}`}
          className="grid size-11 shrink-0 place-items-center rounded-full bg-cloud text-ink transition-colors hover:bg-line disabled:opacity-35"
        >
          <Minus className="size-4" aria-hidden="true" />
        </button>
        <span className="flex min-w-0 flex-1 items-baseline justify-center gap-1.5">
          <input
            id={id}
            inputMode="numeric"
            autoComplete="off"
            value={text}
            onFocus={(event) => event.currentTarget.select()}
            onChange={(event) => {
              const digits = event.target.value.replace(/[^\d]/g, '').slice(0, 12)
              setDraft(digits === '' ? '' : number(Number(digits)))
              const parsed = parseNumber(digits)
              if (parsed !== null && digits !== '') set(parsed)
              if (digits === '') onChange(0)
            }}
            onBlur={() => setDraft(null)}
            className="num w-full min-w-0 bg-transparent text-right text-[1.6rem] font-semibold text-ink outline-none sm:text-[1.8rem]"
            style={{ maxWidth: `${Math.max(2, text.length) + 0.6}ch` }}
          />
          <span className="shrink-0 text-[0.95rem] font-medium text-quiet">{unit}</span>
        </span>
        <button
          type="button"
          onClick={() => set(value + step)}
          disabled={value >= max}
          aria-label={`${stepLabels.more}: ${label}`}
          className="grid size-11 shrink-0 place-items-center rounded-full bg-cloud text-ink transition-colors hover:bg-line disabled:opacity-35"
        >
          <Plus className="size-4" aria-hidden="true" />
        </button>
      </div>
      {(hint || children) && (
        <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-2 text-[0.88rem] text-quiet">
          {hint && <span>{hint}</span>}
          {children}
        </div>
      )}
    </div>
  )
}

/** A small rounded choice under a field. */
export function Chip({
  children,
  onClick,
  active = false,
}: {
  children: ReactNode
  onClick: () => void
  active?: boolean
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={cn(
        'rounded-full border px-3 py-1 text-[0.85rem] font-medium transition-colors',
        active ? 'border-ink bg-ink text-white' : 'border-line bg-white text-ink hover:border-ink/40',
      )}
    >
      {children}
    </button>
  )
}
