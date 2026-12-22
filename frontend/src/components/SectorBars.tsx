import { Link } from 'react-router'

import type { SectorPerformance, SectorPeriod } from '../api/overview'
import { formatPercent, trendClass } from '../lib/format'

/** Sectors ranked by return, each with a bar growing left (down) or right (up) from the center. */
export function SectorBars({
  sectors,
  period,
}: {
  sectors: SectorPerformance[]
  period: SectorPeriod
}) {
  const rows = sectors
    .map((s) => ({ ...s, value: s.returns[period] }))
    .filter((s): s is typeof s & { value: number } => s.value != null)
    .sort((a, b) => b.value - a.value)
  const max = Math.max(0.01, ...rows.map((r) => Math.abs(r.value)))

  return (
    <ul className="divide-y divide-hairline">
      {rows.map((s) => (
        <li key={s.symbol}>
          <Link
            to={`/stocks/${s.symbol}`}
            className="-mx-3 grid h-11 grid-cols-[minmax(0,180px)_1fr_72px] items-center gap-4 rounded-lg px-3 transition-colors duration-150 ease-soft hover:bg-raised"
          >
            <span className="truncate text-sm">
              {s.name} <span className="font-mono text-xs text-muted">{s.symbol}</span>
            </span>
            <span aria-hidden className="relative h-1.5 rounded-full bg-raised">
              <span className="absolute inset-y-0 left-1/2 w-px bg-hairline-strong" />
              <span
                className={`absolute inset-y-0 rounded-full ${s.value >= 0 ? 'bg-up' : 'bg-down'}`}
                style={
                  s.value >= 0
                    ? { left: '50%', width: `${(s.value / max) * 50}%` }
                    : { right: '50%', width: `${(-s.value / max) * 50}%` }
                }
              />
            </span>
            <span className={`num text-right text-sm ${trendClass(s.value)}`}>
              {formatPercent(s.value)}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
