import { ColorType, createChart, LineSeries, LineStyle } from 'lightweight-charts'
import { useEffect, useRef } from 'react'

import type { Decomposition, ModelForecast, ValuePoint } from '../api/forecast'
import { cssVar, useDocumentTheme } from '../hooks/useDocumentTheme'

function baseOptions(units: string) {
  return {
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
      priceFormatter: (v: number) =>
        units === '$' ? '$' + v.toFixed(2) : v.toFixed(2) + (units === '%' ? '%' : ''),
    },
    handleScroll: false,
    handleScale: false,
  }
}

interface Props {
  history: ValuePoint[]
  model: ModelForecast
  units: string
}

/**
 * The recent history as a solid line, then the chosen model's forecast as a
 * dashed accent line with dotted lines for the prediction interval.
 */
export function ForecastChart({ history, model, units }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const theme = useDocumentTheme()

  useEffect(() => {
    const el = ref.current
    if (!el || !history.length) return
    const chart = createChart(el, baseOptions(units))
    const line = (color: string, style: LineStyle, width: 1 | 2) =>
      chart.addSeries(LineSeries, {
        color: cssVar(color),
        lineWidth: width,
        lineStyle: style,
        priceLineVisible: false,
        lastValueVisible: false,
        crosshairMarkerVisible: false,
      })

    const last = history[history.length - 1]
    // Start each forecast line at the last actual value so the lines connect.
    const join = (pick: (p: ModelForecast['forecast'][number]) => number) => [
      { time: last.date, value: last.value },
      ...model.forecast.map((p) => ({ time: p.date, value: pick(p) })),
    ]
    line('--text', LineStyle.Solid, 2).setData(
      history.map((p) => ({ time: p.date, value: p.value })),
    )
    line('--accent', LineStyle.Dotted, 1).setData(join((p) => p.upper))
    line('--accent', LineStyle.Dotted, 1).setData(join((p) => p.lower))
    line('--accent', LineStyle.Dashed, 2).setData(join((p) => p.mean))
    chart.timeScale().fitContent()
    return () => chart.remove()
  }, [history, model, units, theme])

  return (
    <div
      ref={ref}
      role="img"
      aria-label={`${model.name} forecast chart`}
      data-testid="forecast-chart"
      className="h-80 w-full"
    />
  )
}

const PARTS = [
  { key: 'trend', label: 'Trend', color: '--accent' },
  { key: 'seasonal', label: 'Seasonal', color: '--series-2' },
  { key: 'remainder', label: 'Remainder', color: '--muted' },
] as const

type Part = (typeof PARTS)[number]

function PartChart({
  data,
  part,
  units,
  showTime,
}: {
  data: Decomposition
  part: Part
  units: string
  showTime: boolean
}) {
  const ref = useRef<HTMLDivElement>(null)
  const theme = useDocumentTheme()

  useEffect(() => {
    const el = ref.current
    if (!el || !data.points.length) return
    const options = baseOptions(units)
    const chart = createChart(el, {
      ...options,
      timeScale: { ...options.timeScale, visible: showTime },
      // Same axis width on all three, so their dates line up vertically.
      rightPriceScale: { ...options.rightPriceScale, minimumWidth: 72 },
    })
    chart
      .addSeries(LineSeries, {
        color: cssVar(part.color),
        lineWidth: part.key === 'trend' ? 2 : 1,
        priceLineVisible: false,
        lastValueVisible: false,
      })
      .setData(data.points.map((p) => ({ time: p.date, value: p[part.key] })))
    chart.timeScale().fitContent()
    return () => chart.remove()
  }, [data, part, units, showTime, theme])

  return (
    <div>
      <p className="font-mono text-xs text-muted">{part.label}</p>
      <div
        ref={ref}
        role="img"
        aria-label={part.label + ' component chart'}
        className={showTime ? 'h-36 w-full' : 'h-28 w-full'}
      />
    </div>
  )
}

/** Trend, seasonal and remainder as three stacked charts over the same dates. */
export function DecompositionChart({ data, units }: { data: Decomposition; units: string }) {
  return (
    <div className="space-y-3" data-testid="decomposition-chart">
      {PARTS.map((part, i) => (
        <PartChart
          key={part.key}
          data={data}
          part={part}
          units={units}
          showTime={i === PARTS.length - 1}
        />
      ))}
    </div>
  )
}
