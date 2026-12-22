import { Link } from 'react-router'

import type { StockMove } from '../api/overview'
import { formatPercent } from '../lib/format'
import { HEAT_SCALE as SCALE, heatColor } from '../lib/heat'

/** Every S&P 500 stock as a tile, grouped by sector and sorted by today's change. */
export function HeatMap({ stocks }: { stocks: StockMove[] }) {
  const sectors = new Map<string, StockMove[]>()
  for (const s of stocks) sectors.set(s.sector, [...(sectors.get(s.sector) ?? []), s])
  const ordered = [...sectors.entries()].sort((a, b) => b[1].length - a[1].length)

  return (
    <div>
      <div className="space-y-5">
        {ordered.map(([sector, items]) => (
          <section key={sector} aria-label={sector}>
            <h3 className="mb-2 text-sm text-secondary">
              {sector} <span className="font-mono text-xs text-muted">{items.length}</span>
            </h3>
            <ul className="grid grid-cols-[repeat(auto-fill,minmax(64px,1fr))] gap-1">
              {[...items]
                .sort((a, b) => b.change_percent - a.change_percent)
                .map((s) => {
                  return (
                    <li key={s.symbol}>
                      <Link
                        to={`/stocks/${s.symbol}`}
                        title={`${s.name}: ${formatPercent(s.change_percent)}`}
                        style={{ background: heatColor(s.change_percent) }}
                        className="flex h-12 flex-col items-center justify-center rounded-md text-xs text-text transition-[filter] duration-150 ease-soft hover:brightness-95"
                      >
                        <span className="font-medium">{s.symbol}</span>
                        <span className="num font-mono text-[11px] opacity-90">
                          {formatPercent(s.change_percent)}
                        </span>
                      </Link>
                    </li>
                  )
                })}
            </ul>
          </section>
        ))}
      </div>
      <div aria-hidden className="mt-4 flex items-center gap-2 font-mono text-xs text-muted">
        <span>−{SCALE}%</span>
        {[-3, -2, -1, 0, 1, 2, 3].map((v) => (
          <span key={v} className="h-3 w-6 rounded-sm" style={{ background: heatColor(v) }} />
        ))}
        <span>+{SCALE}%</span>
      </div>
    </div>
  )
}
