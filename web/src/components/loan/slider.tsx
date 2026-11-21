import { Slider } from '@base-ui/react/slider'
import { useId, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

/** A labelled slider with its value written beside the label. */
export function LabeledSlider({
  label,
  value,
  valueText,
  onChange,
  min,
  max,
  step,
  hint,
}: {
  label: string
  value: number
  valueText: string
  onChange: (value: number) => void
  min: number
  max: number
  step: number
  hint?: ReactNode
}) {
  const id = useId()
  return (
    <div>
      <div className="flex items-baseline justify-between gap-4">
        <span id={id} className="text-[0.92rem] text-quiet">
          {label}
        </span>
        <span className="num text-[1.15rem] font-semibold text-ink" aria-hidden="true">
          {valueText}
        </span>
      </div>
      <Slider.Root
        value={value}
        onValueChange={(next) => onChange(Array.isArray(next) ? next[0] : (next as number))}
        min={min}
        max={max}
        step={step}
        aria-labelledby={id}
        className="mt-2"
      >
        <Slider.Control className="relative flex h-7 w-full touch-none items-center select-none">
          <Slider.Track className="relative h-2 w-full rounded-full bg-ink/10">
            <Slider.Indicator className="rounded-full bg-brand" />
            <Slider.Thumb
              getAriaLabel={() => label}
              getAriaValueText={() => valueText}
              className={cn(
                'size-6 rounded-full border-[3px] border-brand bg-white shadow-[0_2px_6px_rgb(20_24_51/0.25)] transition-shadow',
                'hover:ring-4 hover:ring-brand/15 has-[:focus-visible]:ring-4 has-[:focus-visible]:ring-brand/30',
              )}
            />
          </Slider.Track>
        </Slider.Control>
      </Slider.Root>
      {hint && <div className="mt-1 flex justify-between text-[0.78rem] text-quiet/80">{hint}</div>}
    </div>
  )
}
