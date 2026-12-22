/** Moves beyond ±3% get the deepest color. */
export const HEAT_SCALE = 3

/**
 * Tile background: green or red mixed into the card color, deeper for bigger
 * moves. The deepest mix is capped per theme (--heat-max) so the normal text
 * color stays readable on every tile in both light and dark mode.
 */
export function heatColor(change: number): string {
  if (change === 0) return 'var(--raised)'
  const strength = Math.min(Math.abs(change) / HEAT_SCALE, 1)
  const color = change > 0 ? 'var(--up)' : 'var(--down)'
  const share = (0.15 + 0.85 * strength).toFixed(2)
  return `color-mix(in oklab, ${color} calc(var(--heat-max) * ${share}), var(--card))`
}
