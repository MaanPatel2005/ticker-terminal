import { Link } from 'react-router'

import type { StockMove } from '../api/overview'
import { formatCompact, formatPercent, formatPrice, trendClass } from '../lib/format'

/** Ranked S&P 500 movers. Shows volume instead of company sector when ranking by activity. */
export function MoversList({
  moves,
  showVolume = false,
}: {
  moves: StockMove[]
  showVolume?: boolean
}) {
  if (!moves.length) return <p className="py-4 text-sm text-muted">No stocks in this list today</p>
  return (
    <ol className="divide-y divide-hairline">
      {moves.map((m, i) => (
        <li key={m.symbol}>
          <Link
            to={`/stocks/${m.symbol}`}
            className="-mx-3 flex h-14 items-center gap-3 rounded-lg px-3 transition-colors duration-150 ease-soft hover:bg-raised"
          >
            <span className="w-5 font-mono text-xs text-muted">{i + 1}</span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium">{m.symbol}</span>
              <span className="block truncate text-xs text-secondary">{m.name}</span>
            </span>
            {showVolume && (
              <span className="num w-20 text-right text-sm text-secondary">
                {formatCompact(m.volume)}
              </span>
            )}
            <span className="num w-24 text-right">
              <span className="block text-sm">{formatPrice(m.price)}</span>
              <span className={`block text-xs ${trendClass(m.change_percent)}`}>
                {formatPercent(m.change_percent)}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ol>
  )
}
