import { vi } from 'vitest'

/**
 * jsdom cannot draw on <canvas>, so tests use a fake chart that records what
 * the app asked it to draw. Real enums and series definitions are kept.
 */
export interface FakeSeries {
  definition: unknown
  options: Record<string, unknown>
  pane: number
  data: unknown[]
  priceLines: unknown[]
}

export interface FakeChart {
  options: Record<string, unknown>
  series: FakeSeries[]
  crosshairHandlers: ((param: unknown) => void)[]
  removed: boolean
}

export const charts: FakeChart[] = []

export function createFakeChart(_el: unknown, options: Record<string, unknown>) {
  const record: FakeChart = { options, series: [], crosshairHandlers: [], removed: false }
  charts.push(record)
  const paneCount = () => Math.max(1, ...record.series.map((s) => s.pane + 1))
  return {
    addSeries: vi.fn((definition: unknown, opts: Record<string, unknown> = {}, pane = 0) => {
      const series: FakeSeries = { definition, options: opts, pane, data: [], priceLines: [] }
      record.series.push(series)
      return {
        setData: (data: unknown[]) => {
          series.data = data
        },
        createPriceLine: (line: unknown) => series.priceLines.push(line),
        _record: series,
      }
    }),
    priceScale: () => ({ applyOptions: vi.fn() }),
    timeScale: () => ({ fitContent: vi.fn() }),
    panes: () => Array.from({ length: paneCount() }, () => ({ setHeight: vi.fn() })),
    subscribeCrosshairMove: (handler: (param: unknown) => void) =>
      record.crosshairHandlers.push(handler),
    unsubscribeCrosshairMove: vi.fn(),
    remove: () => {
      record.removed = true
    },
  }
}
