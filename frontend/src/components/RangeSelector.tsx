import { RANGES, type Range } from './ranges'

interface Props {
  value: Range
  onChange: (range: Range) => void
}

/** Row of time-range buttons that sits under a chart. */
export function RangeSelector({ value, onChange }: Props) {
  return (
    <div role="group" aria-label="Chart range" className="flex gap-1 border-b border-border pb-3">
      {RANGES.map((range) => {
        const active = range === value
        return (
          <button
            key={range}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(range)}
            className={`rounded-full px-3 py-1.5 text-xs font-semibold transition-colors ${
              active
                ? 'bg-accent text-accent-contrast'
                : 'text-muted hover:bg-surface-hover hover:text-text'
            }`}
          >
            {range}
          </button>
        )
      })}
    </div>
  )
}
