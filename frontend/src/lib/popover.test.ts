import { describe, expect, it } from 'vitest'

import { placePopover } from './popover'

const rect = (left: number, bottom = 100) => ({ left, bottom }) as DOMRect

describe('placePopover', () => {
  it('opens under the button when there is room', () => {
    expect(placePopover(rect(200), 1440)).toEqual({ top: 108, left: 200, width: 320 })
  })

  it('shifts left near the right edge', () => {
    expect(placePopover(rect(1300), 1440).left).toBe(1440 - 320 - 8)
  })

  it('never starts off the left edge', () => {
    // Regression: right-aligned key-stat popovers ran off a narrow screen.
    expect(placePopover(rect(-50), 768).left).toBe(8)
  })

  it('shrinks to fit a phone-sized viewport', () => {
    expect(placePopover(rect(20), 320)).toEqual({ top: 108, left: 8, width: 304 })
  })
})
