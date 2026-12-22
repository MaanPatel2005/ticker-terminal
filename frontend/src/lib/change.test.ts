import { describe, expect, it } from 'vitest'

import { makeHistory, makeQuote } from '../test/fixtures'
import { rangeChange } from './change'

describe('rangeChange', () => {
  const quote = makeQuote('AAPL', { previous_close: 100 })

  it('compares 1D against the previous close', () => {
    expect(rangeChange(quote, makeHistory('AAPL'), '1D', 110)).toEqual({ change: 10, percent: 10 })
  })

  it('compares longer ranges against the first close in the range', () => {
    const { change, percent } = rangeChange(quote, makeHistory('AAPL', '1Y'), '1Y', 214.5)
    expect(change).toBeCloseTo(19.5) // first close is 195
    expect(percent).toBeCloseTo(10)
  })

  it('falls back to the quote change without history', () => {
    expect(rangeChange(quote, undefined, '1Y', 110)).toEqual({ change: 2, percent: 1.01 })
  })
})
