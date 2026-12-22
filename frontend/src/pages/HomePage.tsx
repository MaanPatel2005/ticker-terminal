import { useState } from 'react'

import { Card } from '../components/Card'
import { RangeSelector } from '../components/RangeSelector'
import type { Range } from '../components/ranges'

const STARTING_CASH = 100_000

const usd = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' })

const UPCOMING = [
  {
    title: 'Quotes & charts',
    phase: 1,
    text: 'Search any S&P 500 stock or ETF and view its chart.',
  },
  { title: 'Market overview', phase: 3, text: 'Indices, sectors, top movers, and a heat map.' },
  { title: 'Paper trading', phase: 4, text: 'Trade with $100,000 of virtual cash.' },
]

export function HomePage() {
  const [range, setRange] = useState<Range>('1D')

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_340px]">
      {/* Main column */}
      <div>
        <p className="text-sm font-medium text-muted">Paper account value</p>
        <h1 className="num mt-1 text-5xl font-semibold tracking-tight">
          {usd.format(STARTING_CASH)}
        </h1>
        <p className="num mt-2 text-sm font-medium text-muted">
          {usd.format(0)} (0.00%) <span className="font-normal">Today</span>
        </p>

        {/* Chart placeholder — the real chart arrives in Phase 1 */}
        <div className="relative mt-6 h-72" aria-label="Chart placeholder">
          <svg viewBox="0 0 100 40" preserveAspectRatio="none" className="h-full w-full">
            <line
              x1="0"
              y1="20"
              x2="100"
              y2="20"
              stroke="var(--accent)"
              strokeWidth="0.6"
              vectorEffect="non-scaling-stroke"
              style={{ strokeWidth: 2 }}
            />
            <line
              x1="0"
              y1="20"
              x2="100"
              y2="20"
              stroke="var(--muted)"
              strokeDasharray="1 2"
              vectorEffect="non-scaling-stroke"
              opacity="0.4"
            />
          </svg>
          <span className="absolute inset-x-0 top-1/2 mt-4 text-center text-xs text-muted">
            Live charts arrive in Phase 1
          </span>
        </div>

        <RangeSelector value={range} onChange={setRange} />

        <div className="flex items-center justify-between border-b border-border py-5">
          <span className="font-semibold">Buying power</span>
          <span className="num font-semibold">{usd.format(STARTING_CASH)}</span>
        </div>

        <h2 className="mt-10 text-2xl font-semibold tracking-tight">Coming up</h2>
        <ul className="mt-2 divide-y divide-border">
          {UPCOMING.map((item) => (
            <li key={item.title} className="flex items-start justify-between gap-4 py-4">
              <div>
                <div className="font-semibold">{item.title}</div>
                <div className="mt-0.5 text-sm text-muted">{item.text}</div>
              </div>
              <span className="shrink-0 rounded-full bg-surface px-3 py-1 text-xs font-semibold text-muted">
                Phase {item.phase}
              </span>
            </li>
          ))}
        </ul>

        <p className="mt-10 text-xs text-muted">
          Educational project. Data is free and delayed. Not financial advice.
        </p>
      </div>

      {/* Right rail */}
      <aside className="lg:sticky lg:top-24 lg:self-start">
        <Card title="Watchlist">
          <p className="text-sm text-muted">
            Your watchlist will show here, with live prices and mini charts, in Phase 4.
          </p>
        </Card>
      </aside>
    </div>
  )
}
