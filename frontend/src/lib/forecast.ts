import type { EconKey } from '../api/overview'
import { formatPrice } from './format'

/** Economic series offered on the Forecast page, in display order. */
export const ECON_SERIES: { key: EconKey; label: string }[] = [
  { key: 'unemployment', label: 'Unemployment' },
  { key: 'cpi', label: 'Inflation' },
  { key: 'fed_funds', label: 'Fed funds' },
  { key: 'treasury_10y', label: '10Y yield' },
  { key: 'spread_10y2y', label: '10Y−2Y' },
  { key: 'gdp', label: 'GDP growth' },
]

export function formatValue(value: number, units: string): string {
  if (units === '$') return formatPrice(value)
  if (units === '%') return value.toFixed(2) + '%'
  return value.toFixed(2) + ' pts'
}

/** Errors are differences, so a percent series' errors are percentage points. */
export function formatError(value: number | null, units: string): string {
  if (value == null) return '—'
  return units === '$' ? formatPrice(value) : value.toFixed(2) + ' pts'
}

/** 0.123 → "12%"; with `signed`, "+12%" or "−12%". Never "−0%". */
export function formatShare(value: number | null, signed = false): string {
  if (value == null) return '—'
  const rounded = Math.round(value * 100)
  if (rounded === 0) return '0%'
  const sign = rounded < 0 ? '−' : signed ? '+' : ''
  return sign + Math.abs(rounded) + '%'
}
