import { describe, expect, it } from 'vitest'

import {
  formatChartPoint,
  formatCompact,
  formatCountdown,
  formatDate,
  formatNumber,
  formatPercentValue,
  formatRelative,
  formatStatementValue,
  formatPercent,
  formatPrice,
  formatSignedPrice,
  formatStamp,
  trendClass,
} from './format'

describe('number formatting', () => {
  it('formats prices in one style', () => {
    expect(formatPrice(1234.5)).toBe('$1,234.50')
    expect(formatPrice(null)).toBe('—')
  })

  it('signs changes with a real minus sign', () => {
    expect(formatSignedPrice(3.914)).toBe('+$3.91')
    expect(formatSignedPrice(-3.9)).toBe('−$3.90')
    expect(formatSignedPrice(0)).toBe('$0.00')
    expect(formatPercent(1.156)).toBe('+1.16%')
    expect(formatPercent(-0.5)).toBe('−0.50%')
  })

  it('compacts large numbers', () => {
    expect(formatCompact(4.97e12, { dollars: true })).toBe('$4.97T')
    expect(formatCompact(38_700_000)).toBe('38.7M')
    expect(formatCompact(undefined)).toBe('—')
  })

  it('picks a color for the direction', () => {
    expect(trendClass(1)).toBe('text-up')
    expect(trendClass(-1)).toBe('text-down')
    expect(trendClass(0)).toBe('text-muted')
  })
})

describe('time stamps in market time', () => {
  const now = new Date('2026-06-15T20:30:00Z') // 4:30 PM ET

  it('shows only the time for today', () => {
    expect(formatStamp(new Date('2026-06-15T19:55:00Z'), now)).toBe('3:55 PM ET')
  })

  it('adds the date for earlier days', () => {
    expect(formatStamp(new Date('2026-06-12T19:55:00Z'), now)).toBe('Jun 12, 3:55 PM ET')
  })

  it('labels chart points by date or time', () => {
    const t = Date.UTC(2026, 5, 15, 13, 35) / 1000 // 9:35 AM ET
    expect(formatChartPoint(t, true)).toBe('Jun 15, 9:35 AM ET')
    expect(formatChartPoint(t, false)).toBe('Jun 15, 2026')
  })
})

describe('Phase 2 formats', () => {
  it('formats plain numbers and percent values', () => {
    expect(formatNumber(38.08575)).toBe('38.09')
    expect(formatNumber(167000, 0)).toBe('167,000')
    expect(formatNumber(null)).toBe('—')
    expect(formatPercentValue(0.33)).toBe('0.33%')
    expect(formatPercentValue(undefined)).toBe('—')
  })

  it('formats statement values', () => {
    expect(formatStatementValue(114.477e9, false)).toBe('$114.48B')
    expect(formatStatementValue(-9.041e9, false)).toBe('\u2212$9.04B')
    expect(formatStatementValue(233.6e9, false)).toBe('$233.60B')
    expect(formatStatementValue(1.65, true)).toBe('$1.65')
    expect(formatStatementValue(null, false)).toBe('—')
  })

  it('formats news age', () => {
    const now = new Date('2026-06-15T20:00:00Z')
    expect(formatRelative(new Date('2026-06-15T19:59:40Z'), now)).toBe('just now')
    expect(formatRelative(new Date('2026-06-15T19:48:00Z'), now)).toBe('12m ago')
    expect(formatRelative(new Date('2026-06-15T17:00:00Z'), now)).toBe('3h ago')
    expect(formatRelative(new Date('2026-06-12T17:00:00Z'), now)).toBe('Jun 12')
  })
})

describe('Phase 3 formats', () => {
  it('formats countdowns', () => {
    const now = new Date('2026-12-22T06:35:00Z')
    expect(formatCountdown(new Date('2026-12-22T14:30:00Z'), now)).toBe('7h 55m')
    expect(formatCountdown(new Date('2026-12-22T06:47:00Z'), now)).toBe('12m')
    expect(formatCountdown(new Date('2026-12-24T10:35:00Z'), now)).toBe('2d 4h')
    expect(formatCountdown(new Date('2026-12-21T00:00:00Z'), now)).toBe('0m')
  })

  it('formats data dates without time-zone drift', () => {
    expect(formatDate('2026-12-01')).toBe('Dec 1, 2026')
    expect(formatDate('2026-11-01', true)).toBe('Nov 2026')
  })
})
