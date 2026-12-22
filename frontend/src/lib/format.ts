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
// Statement tables always show two decimals so columns line up: $233.60B, not $233.6B.
const compactFixed = new Intl.NumberFormat('en-US', {
  notation: 'compact',
  minimumFractionDigits: 2,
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

/** Plain number with fixed decimals and thousands separators, e.g. 38.09 or 167,000. */
export function formatNumber(value: number | null | undefined, decimals = 2): string {
  if (value == null) return '—'
  return value.toLocaleString('en-US', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })
}

/** A value that is already a percent: 0.33 -> "0.33%". */
export function formatPercentValue(value: number | null | undefined): string {
  return value == null ? '—' : `${value.toFixed(2)}%`
}

/** Statement figures: $114.48B, −$9.04B, or $1.65 for per-share rows. */
export function formatStatementValue(value: number | null, perShare: boolean): string {
  if (value == null) return '—'
  const sign = value < 0 ? MINUS : ''
  if (perShare) return sign + usd.format(Math.abs(value))
  return sign + '$' + compactFixed.format(Math.abs(value))
}

/** "12m ago", "3h ago", then a date like "Jun 12". */
export function formatRelative(date: Date, now: Date = new Date()): string {
  const minutes = Math.round((now.getTime() - date.getTime()) / 60_000)
  if (minutes < 1) return 'just now'
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.round(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  return partsInET(date, { month: 'short', day: 'numeric' })
}

/** "7h 55m", "12m", "2d 4h" until a moment. */
export function formatCountdown(target: Date, now: Date = new Date()): string {
  const minutes = Math.max(0, Math.round((target.getTime() - now.getTime()) / 60_000))
  const days = Math.floor(minutes / 1440)
  const hours = Math.floor((minutes % 1440) / 60)
  const mins = minutes % 60
  if (days > 0) return `${days}d ${hours}h`
  if (hours > 0) return `${hours}h ${mins}m`
  return `${mins}m`
}

/** "Nov 2026" for monthly data, "Dec 18, 2026" for daily. */
export function formatDate(iso: string, monthly = false): string {
  const [y, m, d] = iso.split('-').map(Number)
  const date = new Date(Date.UTC(y, m - 1, d))
  return date.toLocaleDateString('en-US', {
    timeZone: 'UTC',
    month: 'short',
    ...(monthly ? {} : { day: 'numeric' }),
    year: 'numeric',
  })
}

/** API money values are exact decimal strings; convert for display only. */
export function num(value: string | number | null | undefined): number | null {
  if (value == null) return null
  const n = typeof value === 'number' ? value : Number(value)
  return Number.isFinite(n) ? n : null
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
