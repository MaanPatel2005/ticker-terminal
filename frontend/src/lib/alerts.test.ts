import { describe, expect, it } from 'vitest'

import { describeAlert, distance } from './alerts'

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
