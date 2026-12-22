import { RANGES, type Range } from './ranges'

interface Props {
  value: Range
  onChange: (range: Range) => void
}

/** Row of time-range buttons under a chart. The selected range is the one accented item. */
export function RangeSelector({ value, onChange }: Props) {
  return (
    <div role="group" aria-label="Chart range" className="flex gap-1">
      {RANGES.map((range) => {
        const active = range === value
        return (
          <button
            key={range}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(range)}
            className={`h-8 rounded-md px-3 font-mono text-xs transition-colors duration-150 ease-soft ${
              active ? 'bg-raised text-accent' : 'text-secondary hover:bg-raised hover:text-text'
            }`}
          >
            {range}
          </button>
        )
      })}
    </div>
  )
}
