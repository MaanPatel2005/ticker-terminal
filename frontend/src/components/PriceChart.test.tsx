import { act, render } from '@testing-library/react'
import { CandlestickSeries, HistogramSeries, LineSeries } from 'lightweight-charts'
import { describe, expect, it, vi } from 'vitest'

import { charts } from '../test/chartMock'
import { makeHistory } from '../test/fixtures'
import { PriceChart } from './PriceChart'

const bars = makeHistory('AAPL').bars

describe('PriceChart', () => {
  it('draws a line of closes with a previous-close reference', () => {
    render(<PriceChart bars={bars} mode="line" intraday trend={1} referencePrice={196} />)

    const [main] = charts[0].series
    expect(main.definition).toBe(LineSeries)
    expect(main.data).toHaveLength(4)
    expect(main.priceLines).toEqual([expect.objectContaining({ price: 196 })])
  })

  it('draws candles with volume', () => {
    render(<PriceChart bars={bars} mode="candle" intraday={false} trend={-1} />)

    const defs = charts[0].series.map((s) => s.definition)
    expect(defs).toEqual([CandlestickSeries, HistogramSeries])
  })

  it('puts overlays on the price pane and oscillators on their own panes', () => {
    const point = [{ time: bars[3].time, value: 50 }]
    render(
      <PriceChart
        bars={bars}
        mode="line"
        intraday
        trend={0}
        indicators={{ sma20: point, rsi: point, macd: point, macd_signal: point, macd_hist: point }}
      />,
    )

    const panes = charts[0].series.map((s) => s.pane)
    expect(panes).toEqual([0, 0, 1, 2, 2, 2]) // price, sma20, rsi, macd hist/line/signal
  })

  it('reports the hovered value', () => {
    const onHover = vi.fn()
    render(<PriceChart bars={bars} mode="line" intraday trend={0} onHover={onHover} />)
    const chart = charts[0]
    const handle = chart.crosshairHandlers[0]

    act(() => handle({ time: 1, point: { x: 1, y: 1 }, seriesData: new Map() }))
    expect(onHover).toHaveBeenLastCalledWith(null)
  })

  it('renders nothing to the chart without bars', () => {
    render(<PriceChart bars={[]} mode="line" intraday trend={0} />)
    expect(charts).toHaveLength(0)
  })

  it('cleans up the chart on unmount', () => {
    const { unmount } = render(<PriceChart bars={bars} mode="line" intraday trend={0} />)
    unmount()
    expect(charts[0].removed).toBe(true)
  })
})
