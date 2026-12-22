import { ColorType, createChart, LineSeries, LineStyle } from 'lightweight-charts'
import { useEffect, useRef } from 'react'

import type { PerformancePoint } from '../api/trading'
import { cssVar, useDocumentTheme } from '../hooks/useDocumentTheme'
import { num } from '../lib/format'

/**
 * Two lines of percent return since the start: the account (accent) and SPY
 * (quiet, dashed). One point per trading day, plus today.
 */
export function PerformanceChart({ points }: { points: PerformancePoint[] }) {
  const ref = useRef<HTMLDivElement>(null)
  const theme = useDocumentTheme()

  useEffect(() => {
    const el = ref.current
    if (!el || points.length < 2) return
    const chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: 'transparent' },
        textColor: cssVar('--muted'),
        fontFamily: "'IBM Plex Mono', ui-monospace, monospace",
        fontSize: 11,
        attributionLogo: false,
      },
      grid: { vertLines: { visible: false }, horzLines: { color: cssVar('--hairline') } },
      rightPriceScale: { borderVisible: false },
      timeScale: { borderVisible: false },
      localization: {
        priceFormatter: (v: number) => (v > 0 ? '+' : '') + v.toFixed(2) + '%',
      },
      handleScroll: false,
      handleScale: false,
    })

    const benchmark = chart.addSeries(LineSeries, {
      color: cssVar('--series-3'),
      lineWidth: 2,
      lineStyle: LineStyle.Dashed,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    })
    benchmark.setData(
      points
        .filter((p) => p.benchmark_return != null)
        .map((p) => ({ time: p.date, value: num(p.benchmark_return) ?? 0 })),
    )

    const account = chart.addSeries(LineSeries, {
      color: cssVar('--accent'),
      lineWidth: 2,
      priceLineVisible: false,
    })
    account.setData(points.map((p) => ({ time: p.date, value: num(p.account_return) ?? 0 })))
    account.createPriceLine({
      price: 0,
      color: cssVar('--muted'),
      lineWidth: 1,
      lineStyle: LineStyle.Dotted,
      axisLabelVisible: false,
      title: '',
    })

    chart.timeScale().fitContent()
    return () => chart.remove()
  }, [points, theme])

  return <div ref={ref} data-testid="performance-chart" className="h-64 w-full" />
}
