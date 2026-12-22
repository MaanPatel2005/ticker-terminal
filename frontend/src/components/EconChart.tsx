import { ColorType, createChart, LineSeries, LineStyle } from 'lightweight-charts'
import { useEffect, useRef } from 'react'

import type { EconPoint } from '../api/overview'
import { cssVar, useDocumentTheme } from '../hooks/useDocumentTheme'

interface Props {
  points: EconPoint[]
  units: string
  /** Draw a dotted line at zero (useful for growth rates and spreads). */
  zeroLine?: boolean
}

/** History of one economic series as a single accented line. */
export function EconChart({ points, units, zeroLine = false }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const theme = useDocumentTheme()

  useEffect(() => {
    const el = ref.current
    if (!el || !points.length) return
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
      localization: { priceFormatter: (v: number) => `${v.toFixed(2)}${units === '%' ? '%' : ''}` },
      handleScroll: false,
      handleScale: false,
    })
    const series = chart.addSeries(LineSeries, {
      color: cssVar('--accent'),
      lineWidth: 2,
      priceLineVisible: false,
    })
    series.setData(points.map((p) => ({ time: p.date, value: p.value })))
    if (zeroLine) {
      series.createPriceLine({
        price: 0,
        color: cssVar('--muted'),
        lineWidth: 1,
        lineStyle: LineStyle.Dotted,
        axisLabelVisible: false,
        title: '',
      })
    }
    chart.timeScale().fitContent()
    return () => chart.remove()
  }, [points, units, zeroLine, theme])

  return <div ref={ref} data-testid="econ-chart" className="h-72 w-full" />
}
