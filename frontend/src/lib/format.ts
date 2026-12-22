/** One number format across the app: $1,234.56, +$3.91, −1.16%, $4.97T, 38.7M. */

const MINUS = '−'
const ET = 'America/New_York'

const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})
const compact = new Intl.NumberFormat('en-US', {
  notation: 'compact',
  maximumFractionDigits: 2,
})

export function formatPrice(value: number | null | undefined): string {
  return value == null ? '—' : usd.format(value)
}

export function formatSignedPrice(value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? MINUS : ''
  return sign + usd.format(Math.abs(value))
}

export function formatPercent(value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? MINUS : ''
  return `${sign}${Math.abs(value).toFixed(2)}%`
}

export function formatCompact(value: number | null | undefined, { dollars = false } = {}): string {
  if (value == null) return '—'
  return (dollars ? '$' : '') + compact.format(value)
}

/** Tailwind text class for a change: green up, red down, muted flat. */
export function trendClass(value: number): string {
  if (value > 0) return 'text-up'
  if (value < 0) return 'text-down'
  return 'text-muted'
}

function partsInET(date: Date, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat('en-US', { timeZone: ET, ...options }).format(date)
}

/** "3:55 PM ET" today, "Dec 19, 3:55 PM ET" on other days (both in market time). */
export function formatStamp(date: Date, now: Date = new Date()): string {
  const day = (d: Date) => partsInET(d, { year: 'numeric', month: 'numeric', day: 'numeric' })
  const time = partsInET(date, { hour: 'numeric', minute: '2-digit' })
  const prefix =
    day(date) === day(now) ? '' : `${partsInET(date, { month: 'short', day: 'numeric' })}, `
  return `${prefix}${time} ET`
}

/** Label for a hovered chart point. Intraday shows time, daily+ shows the date. */
export function formatChartPoint(unixSeconds: number, intraday: boolean): string {
  const date = new Date(unixSeconds * 1000)
  return intraday
    ? partsInET(date, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) +
        ' ET'
    : partsInET(date, { month: 'short', day: 'numeric', year: 'numeric' })
}

export const MARKET_TIME_ZONE = ET
