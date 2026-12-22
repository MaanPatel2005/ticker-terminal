/** Overlay series drawn on the price pane, keyed by API indicator series name. */
export const OVERLAY_STYLE: Record<string, { color: string; dashed?: boolean; label: string }> = {
  sma20: { color: '--accent', label: 'SMA 20' },
  sma50: { color: '--series-2', label: 'SMA 50' },
  sma200: { color: '--series-3', label: 'SMA 200', dashed: true },
  ema20: { color: '--series-4', label: 'EMA 20' },
  bb_upper: { color: '--series-3', label: 'Upper band', dashed: true },
  bb_middle: { color: '--series-3', label: 'Middle band' },
  bb_lower: { color: '--series-3', label: 'Lower band', dashed: true },
}
