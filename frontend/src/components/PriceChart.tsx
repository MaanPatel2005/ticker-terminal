import {
  CandlestickSeries,
  ColorType,
  createChart,
  HistogramSeries,
  type IChartApi,
  type ISeriesApi,
  LineSeries,
  LineStyle,
  type MouseEventParams,
  type SeriesType,
  type Time,
  TickMarkType,
  type UTCTimestamp,
} from 'lightweight-charts'
import { useEffect, useRef } from 'react'

import type { Bar, Point } from '../api/market'
import { cssVar, useDocumentTheme } from '../hooks/useDocumentTheme'
import { MARKET_TIME_ZONE } from '../lib/format'
import { OVERLAY_STYLE } from './chartStyle'

export type ChartMode = 'line' | 'candle'

export interface ChartHover {
  time: number
  value: number
}

interface Props {
  bars: Bar[]
  mode: ChartMode
  intraday: boolean
  /** Colors the line: green up, red down over the range. */
  trend: number
  /** Dotted horizontal reference, e.g. the previous close on 1D. */
  referencePrice?: number | null
  indicators?: Record<string, Point[]>
  height?: number
  onHover?: (hover: ChartHover | null) => void
}

const asTime = (t: number) => t as UTCTimestamp

function etFormat(seconds: number, options: Intl.DateTimeFormatOptions): string {
  return new Intl.DateTimeFormat('en-US', { timeZone: MARKET_TIME_ZONE, ...options }).format(
    new Date(seconds * 1000),
  )
}

function tickLabel(time: Time, type: TickMarkType): string {
  const t = time as number
  switch (type) {
    case TickMarkType.Year:
      return etFormat(t, { year: 'numeric' })
    case TickMarkType.Month:
      return etFormat(t, { month: 'short' })
    case TickMarkType.DayOfMonth:
      return etFormat(t, { month: 'short', day: 'numeric' })
    default:
      return etFormat(t, { hour: 'numeric', minute: '2-digit' })
  }
}

function withAlpha(hex: string, alpha: number): string {
  const n = hex.replace('#', '')
  if (n.length !== 6) return hex
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(n.slice(i, i + 2), 16))
  return `rgba(${r}, ${g}, ${b}, ${alpha})`
}

const toLine = (points: Point[]) => points.map((p) => ({ time: asTime(p.time), value: p.value }))

/**
 * Price chart built on TradingView Lightweight Charts.
 * Rebuilt whenever its inputs or the theme change, which keeps it simple:
 * data refreshes at most once a minute.
 */
export function PriceChart({
  bars,
  mode,
  intraday,
  trend,
  referencePrice,
  indicators = {},
  height = 320,
  onHover,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null)
  const hoverRef = useRef(onHover)
  const theme = useDocumentTheme()

  useEffect(() => {
    hoverRef.current = onHover
  }, [onHover])

  useEffect(() => {
    const el = containerRef.current
    if (!el || bars.length === 0) return

    const c = {
      text: cssVar('--muted'),
      grid: cssVar('--hairline'),
      up: cssVar('--up'),
      down: cssVar('--down'),
      muted: cssVar('--muted'),
      raised: cssVar('--raised'),
      accent: cssVar('--accent'),
      secondary: cssVar('--secondary'),
    }
    const trendColor = trend > 0 ? c.up : trend < 0 ? c.down : c.muted

    const chart: IChartApi = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: c.text,
        fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
        fontSize: 11,
        attributionLogo: false,
        panes: { separatorColor: c.grid, separatorHoverColor: c.grid },
      },
      grid: { vertLines: { visible: false }, horzLines: { color: c.grid } },
      rightPriceScale: { borderVisible: false },
      timeScale: {
        borderVisible: false,
        timeVisible: intraday,
        secondsVisible: false,
        tickMarkFormatter: tickLabel,
      },
      crosshair: {
        vertLine: { color: c.muted, style: LineStyle.Dashed, labelBackgroundColor: c.secondary },
        horzLine: { color: c.muted, style: LineStyle.Dashed, labelBackgroundColor: c.secondary },
      },
      localization: {
        priceFormatter: (p: number) => p.toFixed(2),
        timeFormatter: (t: Time) =>
          etFormat(
            t as number,
            intraday
              ? { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }
              : { month: 'short', day: 'numeric', year: 'numeric' },
          ),
      },
      handleScroll: false,
      handleScale: false,
    })

    let main: ISeriesApi<SeriesType>
    if (mode === 'candle') {
      main = chart.addSeries(CandlestickSeries, {
        upColor: c.up,
        downColor: c.down,
        wickUpColor: c.up,
        wickDownColor: c.down,
        borderVisible: false,
        priceLineVisible: false,
      })
      main.setData(
        bars.map((b) => ({
          time: asTime(b.time),
          open: b.open,
          high: b.high,
          low: b.low,
          close: b.close,
        })),
      )
      const volume = chart.addSeries(HistogramSeries, {
        priceScaleId: 'volume',
        priceFormat: { type: 'volume' },
        lastValueVisible: false,
        priceLineVisible: false,
      })
      volume.setData(
        bars.map((b) => ({
          time: asTime(b.time),
          value: b.volume,
          color: withAlpha(b.close >= b.open ? c.up : c.down, 0.25),
        })),
      )
      chart.priceScale('volume').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } })
    } else {
      main = chart.addSeries(LineSeries, {
        color: trendColor,
        lineWidth: 2,
        priceLineVisible: false,
        crosshairMarkerRadius: 4,
        crosshairMarkerBorderColor: trendColor,
      })
      main.setData(bars.map((b) => ({ time: asTime(b.time), value: b.close })))
    }

    if (referencePrice != null) {
      main.createPriceLine({
        price: referencePrice,
        color: c.muted,
        lineWidth: 1,
        lineStyle: LineStyle.Dotted,
        axisLabelVisible: false,
        title: '',
      })
    }

    // Overlays on the price pane.
    for (const [name, style] of Object.entries(OVERLAY_STYLE)) {
      const points = indicators[name]
      if (!points?.length) continue
      chart
        .addSeries(LineSeries, {
          color: cssVar(style.color),
          lineWidth: 1,
          lineStyle: style.dashed ? LineStyle.Dashed : LineStyle.Solid,
          priceLineVisible: false,
          lastValueVisible: false,
          crosshairMarkerVisible: false,
        })
        .setData(toLine(points))
    }

    // Oscillators get their own panes under the price.
    let pane = 1
    if (indicators.rsi?.length) {
      const rsi = chart.addSeries(
        LineSeries,
        { color: c.accent, lineWidth: 1, priceLineVisible: false, crosshairMarkerVisible: false },
        pane,
      )
      rsi.setData(toLine(indicators.rsi))
      for (const level of [70, 30]) {
        rsi.createPriceLine({
          price: level,
          color: c.muted,
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          axisLabelVisible: true,
          title: '',
        })
      }
      pane += 1
    }
    if (indicators.macd?.length) {
      chart
        .addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, pane)
        .setData(
          (indicators.macd_hist ?? []).map((p) => ({
            time: asTime(p.time),
            value: p.value,
            color: withAlpha(p.value >= 0 ? c.up : c.down, 0.45),
          })),
        )
      chart
        .addSeries(
          LineSeries,
          {
            color: c.secondary,
            lineWidth: 1,
            priceLineVisible: false,
            crosshairMarkerVisible: false,
          },
          pane,
        )
        .setData(toLine(indicators.macd))
      chart
        .addSeries(
          LineSeries,
          { color: c.accent, lineWidth: 1, priceLineVisible: false, crosshairMarkerVisible: false },
          pane,
        )
        .setData(toLine(indicators.macd_signal ?? []))
    }
    const panes = chart.panes()
    for (let i = 1; i < panes.length; i++) panes[i].setHeight(110)

    chart.timeScale().fitContent()

    const onMove = (param: MouseEventParams) => {
      const data = param.seriesData.get(main)
      if (!param.time || !param.point || !data) {
        hoverRef.current?.(null)
        return
      }
      const value = 'close' in data ? data.close : 'value' in data ? data.value : undefined
      if (value === undefined) return
      hoverRef.current?.({ time: param.time as number, value })
    }
    chart.subscribeCrosshairMove(onMove)

    return () => {
      chart.unsubscribeCrosshairMove(onMove)
      chart.remove()
    }
  }, [bars, mode, intraday, trend, referencePrice, indicators, theme])

  const panesHeight = (indicators.rsi?.length ? 110 : 0) + (indicators.macd?.length ? 110 : 0)

  return (
    <div
      ref={containerRef}
      data-testid="price-chart"
      data-mode={mode}
      style={{ height: height + panesHeight }}
      className="w-full"
    />
  )
}
