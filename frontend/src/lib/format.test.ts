import { describe, expect, it } from 'vitest'

import {
  formatChartPoint,
  formatCompact,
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
