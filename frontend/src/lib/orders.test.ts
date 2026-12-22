import { describe, expect, it } from 'vitest'

import { describeOrder } from './orders'

describe('describeOrder', () => {
  it('explains each order type in plain words', () => {
    expect(describeOrder('buy', 'market', '', 'day')).toBe('Fills right away at the market price')
    expect(describeOrder('buy', 'limit', '95', 'gtc')).toBe(
      'Fills only at $95 or lower. Active until you cancel it',
    )
    expect(describeOrder('short', 'limit', '120', 'day')).toBe(
      'Fills only at $120 or higher. Active until today’s close',
    )
    expect(describeOrder('sell', 'stop', '90', 'day')).toBe(
      'When the price falls to $90, a market order to sell is placed. Active until today’s close',
    )
    expect(describeOrder('cover', 'stop', '', 'gtc')).toBe(
      'When the price rises to your price, a market order to cover is placed. Active until you cancel it',
    )
  })
})
