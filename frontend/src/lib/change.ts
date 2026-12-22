import type { History, Quote } from '../api/market'
import type { Range } from '../components/ranges'

/** Compare against the previous close for 1D, else the first bar of the range. */
export function rangeChange(
  quote: Quote,
  history: History | undefined,
  range: Range,
  price: number,
) {
  const base =
    range === '1D' ? (quote.previous_close ?? history?.bars[0]?.open) : history?.bars[0]?.close
  if (!base) return { change: quote.change, percent: quote.change_percent }
  const change = price - base
  return { change, percent: (change / base) * 100 }
}
