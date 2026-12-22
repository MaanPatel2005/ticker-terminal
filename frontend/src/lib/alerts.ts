import type { Alert, AlertCondition } from '../api/alerts'
import { formatPrice } from './format'

export const CONDITION_LABEL: Record<AlertCondition, string> = {
  price_above: 'Price at or above',
  price_below: 'Price at or below',
  day_move: 'Moves today by',
}

/** "Price at or above $350.00" or "Moves today by 5.00%". */
export function describeAlert(alert: Pick<Alert, 'condition' | 'threshold'>): string {
  const value = Number(alert.threshold)
  const amount = alert.condition === 'day_move' ? value.toFixed(2) + '%' : formatPrice(value)
  return CONDITION_LABEL[alert.condition] + ' ' + amount
}

/**
 * How far the price is from a price alert, e.g. "$4.20 away (1.2%)", or
 * "already met" when the condition is true right now. None for move alerts.
 */
export function distance(
  alert: Pick<Alert, 'condition' | 'threshold'>,
  price: number,
): string | null {
  if (alert.condition === 'day_move') return null
  const target = Number(alert.threshold)
  const met = alert.condition === 'price_above' ? price >= target : price <= target
  if (met) return 'already met'
  const gap = Math.abs(target - price)
  return formatPrice(gap) + ' away (' + ((gap / price) * 100).toFixed(1) + '%)'
}

/**
 * Parse a typed decimal, accepting either "." or "," as the decimal separator
 * (many keyboards outside the US type "0,5"). Anything ambiguous, such as two
 * separators, is rejected with a message rather than silently changed.
 */
export function parseDecimal(text: string): { value: string | null; error: string | null } {
  const trimmed = text.trim()
  if (trimmed === '') return { value: null, error: null }
  const separators = trimmed.match(/[.,]/g) ?? []
  if (separators.length > 1) {
    return { value: null, error: 'Use a single decimal point, for example 0.5' }
  }
  // "1,000" or "12,500" could be a thousands separator or a decimal comma.
  // Guessing either way could store a very different alert, so ask instead.
  // A leading zero ("0,125") can only be a decimal, so that is accepted.
  if (/^[1-9]\d{0,2},\d{3}$/.test(trimmed)) {
    const whole = trimmed.replace(',', '')
    return {
      value: null,
      error: 'Ambiguous: type ' + whole + ' for that whole number, or use a point for decimals',
    }
  }
  const normalized = trimmed.replace(',', '.')
  if (!/^\d*\.?\d+$|^\d+\.$/.test(normalized)) {
    return { value: null, error: 'Enter a number, for example 0.5' }
  }
  return { value: normalized.endsWith('.') ? normalized.slice(0, -1) : normalized, error: null }
}
