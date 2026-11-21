// The owner's own figure placed on a low–typical–high range: a band, a tick and a dot.

/** A round top for the axis, so the band never touches the end of the line. */
function axisEnd(value: number): number {
  if (value <= 0) return 1
  const power = Math.pow(10, Math.floor(Math.log10(value)))
  for (const step of [1, 1.2, 1.25, 1.5, 1.6, 2, 2.5, 3, 4, 5, 6, 8, 10]) {
    if (step * power >= value) return step * power
  }
  return 10 * power
}

/** Keeps a label inside the line at either end: centred in the middle, flush at the edges. */
const anchored = (share: number) => ({
  left: `${share * 100}%`,
  transform: `translateX(-${share * 100}%)`,
})

export function RangeBar({
  low,
  typical,
  high,
  value,
  format,
  youLabel,
  label,
}: {
  low: number
  typical: number | null
  high: number
  value: number
  format: (value: number) => string
  youLabel: string
  /** Read out to screen readers in place of the picture. */
  label: string
}) {
  const end = axisEnd(Math.max(high, value) * 1.1)
  const share = (x: number) => Math.min(1, Math.max(0, x / end))
  const lowAt = share(low)
  const highAt = share(high)
  const typicalAt = typical === null ? null : share(typical)
  const youAt = share(value)
  // The typical figure is labelled only when it has room between the two ends.
  const typicalLabelled = typicalAt !== null && typicalAt - lowAt > 0.2 && highAt - typicalAt > 0.2

  return (
    <div role="img" aria-label={label} className="select-none">
      {/* The owner's figure, above the line. */}
      <div className="relative h-7">
        <span
          className="absolute bottom-1.5 whitespace-nowrap text-[0.85rem] text-ink transition-[left,transform] duration-500 ease-out"
          style={anchored(youAt)}
        >
          <span className="text-quiet">{youLabel}</span>{' '}
          <span className="num font-semibold">{format(value)}</span>
        </span>
      </div>

      <div className="relative h-3">
        <div className="absolute inset-0 rounded-full bg-ink/[0.07]" />
        <div
          className="absolute inset-y-0 rounded-full bg-brand/25"
          style={{ left: `${lowAt * 100}%`, width: `${Math.max(0.01, highAt - lowAt) * 100}%` }}
        />
        {typicalAt !== null && (
          <span
            className="absolute -top-1 h-5 w-[2px] -translate-x-1/2 rounded-full bg-brand"
            style={{ left: `${typicalAt * 100}%` }}
          />
        )}
        <span
          className="absolute top-1/2 size-[1.15rem] -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] border-white bg-ink shadow-[0_1px_4px_rgb(15_23_48/0.35)] transition-[left] duration-500 ease-out"
          style={{ left: `${youAt * 100}%` }}
        />
      </div>

      {/* The range itself, below the line: low end, typical, high end. */}
      <div className="relative mt-2 h-5 text-[0.8rem] text-quiet">
        <span
          className="num absolute whitespace-nowrap"
          style={
            lowAt < 0.3
              ? anchored(lowAt)
              : { left: `${lowAt * 100}%`, transform: 'translateX(calc(-100% + 0.5rem))' }
          }
        >
          {format(low)}
        </span>
        {typicalLabelled && typical !== null && (
          <span
            className="num absolute -translate-x-1/2 whitespace-nowrap font-medium text-brand-ink"
            style={{ left: `${(typicalAt as number) * 100}%` }}
          >
            {format(typical)}
          </span>
        )}
        <span
          className="num absolute whitespace-nowrap"
          style={
            highAt > 0.7
              ? anchored(highAt)
              : { left: `${highAt * 100}%`, transform: 'translateX(-0.5rem)' }
          }
        >
          {format(high)}
        </span>
      </div>
    </div>
  )
}

/** What the marks of the range bar mean, said once above the bars. */
export function RangeLegend({ range, typical, you }: { range: string; typical: string; you: string }) {
  return (
    <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-[0.8rem] text-quiet">
      <li className="flex items-center gap-2">
        <span className="h-2.5 w-6 rounded-full bg-brand/25" aria-hidden="true" />
        {range}
      </li>
      <li className="flex items-center gap-2">
        <span className="h-3.5 w-[2px] rounded-full bg-brand" aria-hidden="true" />
        {typical}
      </li>
      <li className="flex items-center gap-2">
        <span className="size-3 rounded-full border-2 border-white bg-ink shadow-[0_0_0_1px_rgb(15_23_48/0.2)]" aria-hidden="true" />
        {you}
      </li>
    </ul>
  )
}
