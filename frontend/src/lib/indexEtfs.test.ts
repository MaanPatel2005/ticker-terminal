import { describe, expect, it } from 'vitest'

import { INDEX_ETF } from './indexEtfs'

describe('INDEX_ETF', () => {
  it('links each index to a fund that tracks that same index', () => {
    // Regression: the Nasdaq Composite card linked to QQQ, which tracks the Nasdaq-100.
    expect(INDEX_ETF['^IXIC']).toBe('ONEQ')
    expect(INDEX_ETF['^GSPC']).toBe('SPY')
    expect(INDEX_ETF['^VIX']).toBeUndefined() // no matching fund, so no chart link
  })
})
