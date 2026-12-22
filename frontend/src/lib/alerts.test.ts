import { describe, expect, it } from 'vitest'

import { describeAlert, distance, parseDecimal } from './alerts'

describe('alert helpers', () => {
  it('describes each condition', () => {
    expect(describeAlert({ condition: 'price_above', threshold: '350' })).toBe(
      'Price at or above $350.00',
    )
    expect(describeAlert({ condition: 'day_move', threshold: '5' })).toBe('Moves today by 5.00%')
  })

  it('measures the distance to a price alert', () => {
    expect(distance({ condition: 'price_above', threshold: '110' }, 100)).toBe(
      '$10.00 away (10.0%)',
    )
    expect(distance({ condition: 'price_below', threshold: '90' }, 100)).toBe('$10.00 away (10.0%)')
    expect(distance({ condition: 'price_below', threshold: '120' }, 100)).toBe('already met')
    expect(distance({ condition: 'day_move', threshold: '5' }, 100)).toBeNull()
  })
})

describe('parseDecimal', () => {
  it('accepts a decimal point or a decimal comma', () => {
    // Regression: "0,5" used to become "05", a 5% alert instead of 0.5%.
    expect(parseDecimal('0,5')).toEqual({ value: '0.5', error: null })
    expect(parseDecimal('0.5')).toEqual({ value: '0.5', error: null })
    expect(parseDecimal('350')).toEqual({ value: '350', error: null })
    expect(parseDecimal('12.')).toEqual({ value: '12', error: null })
    expect(parseDecimal('')).toEqual({ value: null, error: null })
  })

  it('rejects ambiguous input instead of guessing', () => {
    expect(parseDecimal('1,000.5').error).toMatch(/single decimal point/)
    expect(parseDecimal('1.2.3').error).toMatch(/single decimal point/)
  })
})

describe('parseDecimal thousands commas (review of #12)', () => {
  it('rejects a thousands-shaped comma instead of reading 1,000 as 1', () => {
    expect(parseDecimal('1,000')).toEqual({
      value: null,
      error: 'Ambiguous: type 1000 for that whole number, or use a point for decimals',
    })
    expect(parseDecimal('12,500').error).toMatch(/Ambiguous: type 12500/)
  })

  it('still accepts unambiguous decimal commas', () => {
    expect(parseDecimal('0,5').value).toBe('0.5')
    expect(parseDecimal('1,25').value).toBe('1.25')
    expect(parseDecimal('0,125').value).toBe('0.125')
    expect(parseDecimal('1000').value).toBe('1000')
  })
})
