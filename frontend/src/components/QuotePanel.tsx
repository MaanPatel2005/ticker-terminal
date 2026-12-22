import { useMemo, useState } from 'react'

import { ApiError } from '../api/client'
import { useLiveSymbols } from '../hooks/live'
import { useHistory, useQuote } from '../hooks/market'
import type { GlossaryTerm } from '../help/glossary'
import {
  formatChartPoint,
  formatPercent,
  formatPrice,
  formatSignedPrice,
  trendClass,
} from '../lib/format'
import { HelpTip } from './HelpTip'
import { rangeChange } from '../lib/change'
import { OVERLAY_STYLE } from './chartStyle'
import { type ChartHover, type ChartMode, PriceChart } from './PriceChart'
import { INTRADAY_RANGES, RANGE_LABEL, type Range } from './ranges'
import { RangeSelector } from './RangeSelector'
import { Segmented } from './Segmented'
import { Stamp } from './Stamp'

interface IndicatorOption {
  key: string
  label: string
  /** The API series that shows this indicator has data. */
  series: string
  /** CSS variable of the legend dot, matching the chart line. */
  color: string
}

const INDICATOR_GROUPS: { term: GlossaryTerm; options: IndicatorOption[] }[] = [
  {
    term: 'sma',
    options: [
      { key: 'sma20', series: 'sma20', label: 'SMA 20', color: OVERLAY_STYLE.sma20.color },
      { key: 'sma50', series: 'sma50', label: 'SMA 50', color: OVERLAY_STYLE.sma50.color },
      { key: 'sma200', series: 'sma200', label: 'SMA 200', color: OVERLAY_STYLE.sma200.color },
    ],
  },
  {
    term: 'ema',
    options: [{ key: 'ema20', series: 'ema20', label: 'EMA 20', color: OVERLAY_STYLE.ema20.color }],
  },
  {
    term: 'bollinger',
    options: [
      {
        key: 'bbands',
        series: 'bb_middle',
        label: 'Bollinger',
        color: OVERLAY_STYLE.bb_middle.color,
      },
    ],
  },
  { term: 'rsi', options: [{ key: 'rsi', series: 'rsi', label: 'RSI', color: '--accent' }] },
  { term: 'macd', options: [{ key: 'macd', series: 'macd', label: 'MACD', color: '--accent' }] },
]

const EMPTY: Record<string, never> = {}
const ALL_OPTIONS = INDICATOR_GROUPS.flatMap((g) => g.options)

interface Props {
  symbol: string
  /** Line above the price, e.g. the company name. */
  heading: React.ReactNode
  showControls?: boolean
}

/** The big price, its change, and the main chart with range and indicator controls. */
export function QuotePanel({ symbol, heading, showControls = false }: Props) {
  const [range, setRange] = useState<Range>('1D')
  const [mode, setMode] = useState<ChartMode>('line')
  const [selected, setSelected] = useState<string[]>([])
  const [hover, setHover] = useState<ChartHover | null>(null)

  const quote = useQuote(symbol)
  useLiveSymbols([symbol])
  const history = useHistory(symbol, range, selected)
  const intraday = INTRADAY_RANGES.has(range)

  // Overall trend of the visible range decides the line color.
  const trend = useMemo(() => {
    if (!quote.data) return 0
    return rangeChange(quote.data, history.data, range, quote.data.price).change
  }, [quote.data, history.data, range])

  if (quote.isError) return <QuoteError symbol={symbol} error={quote.error} />
  if (!quote.data) return <QuoteSkeleton />

  const q = quote.data
  const price = hover?.value ?? q.price
  const { change, percent } = rangeChange(q, history.data, range, price)

  // Selected indicators that came back empty: the range has too few bars for them.
  const missing = history.data
    ? ALL_OPTIONS.filter(
        (o) => selected.includes(o.key) && !history.data.indicators[o.series]?.length,
      ).map((o) => o.label)
    : []

  function toggle(key: string) {
    setSelected((s) => (s.includes(key) ? s.filter((k) => k !== key) : [...s, key]))
  }

  return (
    <section aria-label={`${symbol} price`}>
      <div className="text-sm text-secondary">{heading}</div>
      <p className="num mt-1 text-5xl leading-[1.05] font-medium tracking-[-0.02em]">
        {formatPrice(price)}
      </p>
      <p className="num mt-2 flex flex-wrap items-center gap-x-2 text-sm">
        <span className={trendClass(change)}>
          {formatSignedPrice(change)} ({formatPercent(percent)})
        </span>
        <span className="text-secondary">
          {hover ? formatChartPoint(hover.time, intraday) : RANGE_LABEL[range]}
        </span>
        <HelpTip term="price_change" />
      </p>
      <p className="mt-1">
        <Stamp asOf={q.as_of} stale={q.stale || history.data?.stale} />
      </p>

      <div className="mt-6">
        {history.data && history.data.bars.length > 0 ? (
          <PriceChart
            bars={history.data.bars}
            mode={mode}
            intraday={intraday}
            trend={trend}
            referencePrice={range === '1D' ? q.previous_close : null}
            indicators={history.data.indicators ?? EMPTY}
            onHover={setHover}
          />
        ) : (
          <div className="grid h-80 place-items-center text-sm text-muted">
            {history.isError
              ? 'Chart data is unavailable right now'
              : history.isSuccess
                ? 'No trades in this range yet'
                : 'Loading chart'}
          </div>
        )}
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-4 border-b border-hairline pb-4">
        <RangeSelector value={range} onChange={setRange} />
        {showControls && (
          <div className="flex items-center gap-1">
            <Segmented
              label="Chart type"
              value={mode}
              onChange={setMode}
              options={[
                { value: 'line', label: 'Line' },
                { value: 'candle', label: 'Candles' },
              ]}
            />
            <HelpTip term={mode === 'line' ? 'line_chart' : 'candlestick'} />
          </div>
        )}
      </div>

      {showControls && (
        <div
          role="group"
          aria-label="Indicators"
          className="flex flex-wrap items-center gap-x-5 gap-y-2 border-b border-hairline py-3"
        >
          <span className="text-sm text-secondary">Indicators</span>
          {INDICATOR_GROUPS.map((group) => (
            <span key={group.term} className="flex items-center gap-1">
              {group.options.map((o) => {
                const on = selected.includes(o.key)
                return (
                  <button
                    key={o.key}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggle(o.key)}
                    className={`flex h-7 items-center gap-1.5 rounded-md px-2 text-xs transition-colors duration-150 ease-soft ${
                      on ? 'bg-raised text-text' : 'text-secondary hover:bg-raised hover:text-text'
                    }`}
                  >
                    <span
                      aria-hidden
                      className="h-2 w-2 rounded-full border"
                      style={{
                        borderColor: `var(${o.color})`,
                        background: on ? `var(${o.color})` : 'transparent',
                      }}
                    />
                    {o.label}
                  </button>
                )
              })}
              <HelpTip term={group.term} />
            </span>
          ))}
          {missing.length > 0 && (
            <p role="note" className="basis-full text-sm text-muted">
              {missing.join(', ')} {missing.length === 1 ? 'needs' : 'need'} more bars than this
              range has. Try a longer range
            </p>
          )}
        </div>
      )}
    </section>
  )
}

function QuoteSkeleton() {
  return (
    <div aria-label="Loading quote" className="space-y-3">
      <div className="h-4 w-40 rounded bg-raised" />
      <div className="h-12 w-64 rounded bg-raised" />
      <div className="h-4 w-48 rounded bg-raised" />
      <div className="mt-6 h-80 rounded-xl bg-raised" />
    </div>
  )
}

function QuoteError({ symbol, error }: { symbol: string; error: Error }) {
  const notFound = error instanceof ApiError && error.status === 404
  return (
    <div className="max-w-lg py-12">
      <h1 className="text-3xl font-medium">
        {notFound ? `No match for ${symbol}` : 'Data unavailable'}
      </h1>
      <p className="mt-3 text-secondary">
        {notFound
          ? 'Ticker Terminal covers the S&P 500 and common ETFs. Try the search above.'
          : 'The market data provider is not responding. Ticker Terminal retries on its own, so check back in a minute.'}
      </p>
    </div>
  )
}
