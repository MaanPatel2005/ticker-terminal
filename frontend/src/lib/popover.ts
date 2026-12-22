const WIDTH = 320
const MARGIN = 8

export interface Position {
  top: number
  left: number
  width: number
}

/** Place the popover under the button, shifted so it never leaves the viewport. */
export function placePopover(button: DOMRect, viewportWidth: number): Position {
  const width = Math.min(WIDTH, viewportWidth - MARGIN * 2)
  const left = Math.min(Math.max(button.left, MARGIN), viewportWidth - width - MARGIN)
  return { top: button.bottom + MARGIN, left, width }
}
