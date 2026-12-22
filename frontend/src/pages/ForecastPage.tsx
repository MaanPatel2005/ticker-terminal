import { type FormEvent, useState } from 'react'
import { useSearchParams } from 'react-router'

import type { ForecastResult, ModelKey } from '../api/forecast'
import type { EconKey } from '../api/overview'
import { DecompositionChart, ForecastChart } from '../components/ForecastChart'
import { HelpTip } from '../components/HelpTip'
import { Segmented } from '../components/Segmented'
import type { GlossaryTerm } from '../help/glossary'
import { useEconForecast, useStockForecast } from '../hooks/forecast'
import { formatDate } from '../lib/format'
import { ECON_SERIES, formatError, formatShare, formatValue } from '../lib/forecast'

type Kind = 'stock' | 'econ'

const STOCK_HORIZONS = [
  { value: '5', label: '1 week' },
  { value: '21', label: '1 month' },
  { value: '63', label: '3 months' },
]
const MONTHLY_HORIZONS = [
  { value: '6', label: '6 months' },
  { value: '12', label: '1 year' },
  { value: '24', label: '2 years' },
]
const QUARTERLY_HORIZONS = [
  { value: '4', label: '1 year' },
  { value: '8', label: '2 years' },
]

const MODEL_TERM: Record<ModelKey, GlossaryTerm> = {
  naive: 'model_naive',
  drift: 'model_drift',
  ets: 'model_ets',
  arima: 'model_arima',
}

/** How many recent points to draw before the forecast. */
const SHOWN = { stock: 126, econ: 120 }

function horizonsFor(kind: Kind, series: EconKey) {
  if (kind === 'stock') return STOCK_HORIZONS
  return series === 'gdp' ? QUARTERLY_HORIZONS : MONTHLY_HORIZONS
}

/** Statistical forecasts for a stock or an economic series, with honest backtests. */
export function ForecastPage() {
  const [params, setParams] = useSearchParams()
  const kind: Kind = params.get('kind') === 'econ' ? 'econ' : 'stock'
  const symbol = (params.get('symbol') ?? 'SPY').toUpperCase()
  const seriesParam = params.get('series') as EconKey | null
  const series: EconKey = ECON_SERIES.some((s) => s.key === seriesParam)
    ? seriesParam!
    : 'unemployment'
  const horizons = horizonsFor(kind, series)
  const horizon = horizons.some((h) => h.value === params.get('h'))
    ? params.get('h')!
    : (horizons[1]?.value ?? horizons[0].value)

  const update = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value == null) next.delete(key)
      else next.set(key, value)
    }
    setParams(next, { replace: true })
  }

  const stock = useStockForecast(kind === 'stock' ? symbol : null, Number(horizon))
  const econ = useEconForecast(kind === 'econ' ? series : null, Number(horizon))
  const query = kind === 'stock' ? stock : econ

  const [typed, setTyped] = useState(symbol)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const next = typed.trim().toUpperCase()
    if (next) update({ symbol: next })
  }

  return (
    <div>
      <h1 className="flex items-center gap-1 text-3xl font-medium">
        Forecast <HelpTip term="forecast" />
      </h1>
      <p className="mt-1 max-w-2xl text-sm text-secondary">
        Four statistical models project the series forward, each scored on how it would have done in
        the past. For learning, not investment advice.
      </p>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <Segmented
          label="What to forecast"
          value={kind}
          options={[
            { value: 'stock', label: 'Stock' },
            { value: 'econ', label: 'Economy' },
          ]}
          onChange={(v) => update({ kind: v, h: null })}
        />
        {kind === 'stock' ? (
          <form onSubmit={submit} className="flex items-center gap-2">
            <input
              aria-label="Symbol"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              maxLength={10}
              className="h-8 w-28 rounded-lg border border-hairline bg-card px-3 font-mono text-sm uppercase"
            />
            <button
              type="submit"
              className="h-8 rounded-lg border border-hairline px-3 text-sm transition-colors duration-150 ease-soft hover:bg-raised"
            >
              Forecast
            </button>
          </form>
        ) : (
          <Segmented
            label="Series"
            value={series}
            options={ECON_SERIES.map((s) => ({ value: s.key, label: s.label }))}
            onChange={(v) => update({ series: v, h: null })}
          />
        )}
        <Segmented
          label="Horizon"
          value={horizon}
          options={horizons}
          onChange={(v) => update({ h: v })}
        />
      </div>

      {query.isError ? (
        <p role="alert" className="mt-8 text-sm text-down">
          {query.error.message}
        </p>
      ) : !query.data ? (
        <div aria-label="Running models" className="mt-8 h-80 rounded-xl bg-raised" />
      ) : (
        <ForecastView key={query.data.kind + query.data.id} data={query.data} kind={kind} />
      )}
    </div>
  )
}

/** Barely beating naive is not a real win, so say so. */
const MEANINGFUL_SKILL = 0.05

function verdict(data: ForecastResult, kind: Kind): string {
  const best = data.models.find((m) => m.key === data.best)
  if (!best || best.key === 'naive') {
    return (
      `No model beat the naive forecast for ${data.title}. ` +
      (kind === 'stock'
        ? 'For stock prices this is normal: day-to-day changes are close to unpredictable.'
        : 'The series is hard to predict from its own past alone.')
    )
  }
  const skill = best.backtest.skill ?? 0
  if (skill < MEANINGFUL_SKILL) {
    return `${best.name} had the lowest error, but only ${formatShare(skill)} less than naive: essentially no better.`
  }
  return `${best.name} had the lowest error, ${formatShare(skill)} less than naive.`
}

function ForecastView({ data, kind }: { data: ForecastResult; kind: Kind }) {
  const [picked, setPicked] = useState<ModelKey | null>(null)
  const selectedKey = picked ?? data.best ?? data.models[0]?.key
  const model = data.models.find((m) => m.key === selectedKey) ?? data.models[0]
  const naive = data.models.find((m) => m.key === 'naive')
  const monthly = kind === 'econ'
  const end = model?.forecast[model.forecast.length - 1]
  const lastActual = data.history[data.history.length - 1]
  const levelPct = Math.round(data.level * 100)

  if (!model || !end) return null

  return (
    <>
      <section aria-labelledby="forecast-chart" className="mt-8">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="forecast-chart" className="text-xl font-medium">
              {data.title}
            </h2>
            <p className="mt-1 font-mono text-xs text-muted">
              {data.frequency} · last actual {formatValue(lastActual.value, data.units)} on{' '}
              {formatDate(lastActual.date, monthly)} · source {data.source}
            </p>
          </div>
          <Segmented
            label="Model"
            value={model.key}
            options={data.models.map((m) => ({ value: m.key, label: m.name }))}
            onChange={setPicked}
          />
        </div>

        <p role="status" className="mt-4 text-sm">
          <span className="font-medium">{model.name}</span> expects{' '}
          <span className="num font-medium">{formatValue(end.mean, data.units)}</span> by{' '}
          {formatDate(end.date, monthly)}, with a {levelPct}% range of{' '}
          <span className="num">
            {formatValue(end.lower, data.units)} to {formatValue(end.upper, data.units)}
          </span>
          <HelpTip term="prediction_interval" />
        </p>
        <p className="mt-1 text-xs text-muted">{model.details}</p>

        <div className="mt-4">
          <ForecastChart
            history={data.history.slice(-SHOWN[kind])}
            model={model}
            units={data.units}
          />
        </div>
      </section>

      <section aria-labelledby="backtest" className="mt-12">
        <h2 id="backtest" className="flex items-center gap-1 text-xl font-medium">
          How each model did in the past <HelpTip term="backtest" />
        </h2>
        <p className="mt-1 text-sm text-secondary">
          {verdict(data, kind)} Tested {naive?.backtest.origins ?? 0} times, {data.horizon}{' '}
          {data.step_label}s ahead each time.
        </p>
        <table aria-label="Backtest results" className="mt-4 w-full text-sm">
          <thead className="text-left text-xs text-muted">
            <tr className="border-b border-hairline">
              <th className="py-2 font-normal">Model</th>
              <th className="py-2 text-right font-normal">
                <span className="inline-flex items-center gap-0.5">
                  Typical error <HelpTip term="mae" />
                </span>
              </th>
              <th className="py-2 text-right font-normal">
                <span className="inline-flex items-center gap-0.5">
                  RMSE <HelpTip term="rmse" />
                </span>
              </th>
              <th className="py-2 text-right font-normal">
                <span className="inline-flex items-center gap-0.5">
                  MAPE <HelpTip term="mape" />
                </span>
              </th>
              <th className="py-2 text-right font-normal">
                <span className="inline-flex items-center gap-0.5">
                  In range <HelpTip term="interval_coverage" />
                </span>
              </th>
              <th className="py-2 text-right font-normal">
                <span className="inline-flex items-center gap-0.5">
                  vs naive <HelpTip term="forecast_skill" />
                </span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            {data.models.map((m) => (
              <tr key={m.key}>
                <td className="py-2.5">
                  <span className="inline-flex items-center gap-0.5">
                    {m.name} <HelpTip term={MODEL_TERM[m.key]} />
                  </span>
                  {m.key === data.best && (
                    <span className="ml-2 font-mono text-xs text-accent">lowest error</span>
                  )}
                </td>
                <td className="num py-2.5 text-right">{formatError(m.backtest.mae, data.units)}</td>
                <td className="num py-2.5 text-right">
                  {formatError(m.backtest.rmse, data.units)}
                </td>
                <td className="num py-2.5 text-right">
                  {m.backtest.mape == null ? '—' : m.backtest.mape.toFixed(1) + '%'}
                </td>
                <td className="num py-2.5 text-right">{formatShare(m.backtest.coverage)}</td>
                <td
                  className={`num py-2.5 text-right ${
                    (m.backtest.skill ?? 0) > 0
                      ? 'text-up'
                      : (m.backtest.skill ?? 0) < 0
                        ? 'text-down'
                        : ''
                  }`}
                >
                  {m.key === 'naive' ? 'baseline' : formatShare(m.backtest.skill, true)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {data.decomposition && (
        <section aria-labelledby="decomposition" className="mt-12">
          <h2 id="decomposition" className="flex items-center gap-1 text-xl font-medium">
            Trend and seasonality <HelpTip term="decomposition" />
          </h2>
          <p className="mt-1 text-sm text-secondary">
            Trend strength{' '}
            <span className="num text-text">{data.decomposition.trend_strength.toFixed(2)}</span>,
            seasonal strength{' '}
            <span className="num text-text">{data.decomposition.seasonal_strength.toFixed(2)}</span>{' '}
            (0 = none, 1 = dominant). Cycle: {data.decomposition.period} {data.step_label}s.
          </p>
          <div className="mt-4">
            <DecompositionChart data={data.decomposition} units={data.units} />
          </div>
        </section>
      )}
    </>
  )
}
