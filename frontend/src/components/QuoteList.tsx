import { Link } from 'react-router'

import type { Quote } from '../api/market'
import { useLiveSymbols } from '../hooks/live'
import { formatPercent, formatPrice, trendClass } from '../lib/format'

interface Props {
  quotes: Quote[]
  /** Optional short label per symbol (e.g. sector names) instead of the company name. */
  labels?: Record<string, string>
  /** Draw a thin bar per row scaled to the biggest move. */
  showBars?: boolean
}

/** Compact ranked list of quotes. Each row opens the stock page. */
export function QuoteList({ quotes, labels, showBars = false }: Props) {
  useLiveSymbols(quotes.map((q) => q.symbol))
  const maxMove = Math.max(0.01, ...quotes.map((q) => Math.abs(q.change_percent)))
  return (
    <ul className="divide-y divide-hairline">
      {quotes.map((q) => (
        <li key={q.symbol}>
          <Link
            to={`/stocks/${q.symbol}`}
            className="-mx-3 flex h-14 items-center gap-3 rounded-lg px-3 transition-colors duration-150 ease-soft hover:bg-raised"
          >
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium">{q.symbol}</span>
              <span className="block truncate text-xs text-secondary">
                {labels?.[q.symbol] ?? q.name}
              </span>
            </span>
            {showBars && (
              <span aria-hidden className="relative h-1 w-24 rounded-full bg-raised">
                <span
                  className={`absolute inset-y-0 left-0 rounded-full ${
                    q.change_percent >= 0 ? 'bg-up' : 'bg-down'
                  }`}
                  style={{ width: `${(Math.abs(q.change_percent) / maxMove) * 100}%` }}
                />
              </span>
            )}
            <span className="num w-24 text-right">
              <span className="block text-sm">{formatPrice(q.price)}</span>
              <span className={`block text-xs ${trendClass(q.change_percent)}`}>
                {formatPercent(q.change_percent)}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
