import { describe, expect, it } from 'vitest'

import { heatColor } from './heat'

describe('heatColor', () => {
  it('is neutral for no change', () => {
    expect(heatColor(0)).toBe('var(--raised)')
  })

  it('uses green for gains and red for losses, deeper for bigger moves', () => {
    expect(heatColor(0.5)).toContain('var(--up) calc(var(--heat-max) * 0.29)')
    expect(heatColor(-3)).toContain('var(--down) calc(var(--heat-max) * 1.00)')
    expect(heatColor(-9)).toContain('var(--down) calc(var(--heat-max) * 1.00)') // capped
  })
})
