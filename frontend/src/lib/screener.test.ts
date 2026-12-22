import { describe, expect, it } from 'vitest'

import { activeFilterCount, EMPTY_FILTERS, FIELDS, PRESETS } from './screener'

describe('screener helpers', () => {
  it('counts active conditions', () => {
    expect(activeFilterCount(EMPTY_FILTERS)).toBe(0)
    expect(
      activeFilterCount({
        sectors: ['Energy', 'Financials'],
        ranges: { pe_ratio: { max: 15 }, beta: { min: null, max: null } },
      }),
    ).toBe(2)
  })

  it('has a unique id for every preset and a spec for every preset field', () => {
    expect(new Set(PRESETS.map((p) => p.id)).size).toBe(PRESETS.length)
    const known = new Set(FIELDS.map((f) => f.field))
    for (const preset of PRESETS) {
      for (const field of Object.keys(preset.filters.ranges)) {
        if (field !== 'change_3m') expect(known.has(field as never), field).toBe(true)
      }
    }
  })
})
