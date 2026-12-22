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
