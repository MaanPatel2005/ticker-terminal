import { http, HttpResponse } from 'msw'

import type { ForecastResult, ModelForecast, ModelKey } from '../api/forecast'

const NAMES: Record<ModelKey, string> = {
  naive: 'Naive',
  drift: 'Drift',
  ets: 'Exponential smoothing',
  arima: 'ARIMA',
}

function model(key: ModelKey, mean: number, skill: number, mae: number): ModelForecast {
  return {
    key,
    name: NAMES[key],
    details: key === 'arima' ? 'ARIMA(1,1,0) with drift, picked by AIC' : 'details for ' + key,
    forecast: [
      { date: '2026-12-23', mean, lower: mean - 5, upper: mean + 5 },
      { date: '2026-12-24', mean: mean + 1, lower: mean - 8, upper: mean + 10 },
    ],
    backtest: { mae, rmse: mae * 1.3, mape: 2.5, coverage: 0.8, skill, origins: 5 },
  }
}

/** A stock where, as usual, nothing beats the naive forecast. */
export function stockForecast(symbol = 'AAPL', horizon = 21): ForecastResult {
  return {
    kind: 'stock',
    id: symbol,
    title: symbol,
    units: '$',
    frequency: 'Daily (trading days)',
    step_label: 'trading day',
    horizon,
    level: 0.8,
    history: [
      { date: '2026-12-21', value: 198 },
      { date: '2026-12-22', value: 200 },
    ],
    models: [
      model('naive', 200, 0, 9),
      model('drift', 201, -0.04, 9.36),
      model('ets', 203, -0.02, 9.18),
      model('arima', 202, -0.01, 9.09),
    ],
    best: 'naive',
    decomposition: null,
    as_of: '2026-12-22T21:00:00Z',
    source: 'yfinance',
  }
}

/** A monthly series where ETS wins, with a trend/seasonal breakdown. */
export function econForecast(key = 'unemployment', horizon = 12): ForecastResult {
  return {
    kind: 'econ',
    id: key,
    title: key === 'gdp' ? 'Real GDP growth (annualized)' : 'Unemployment rate',
    units: '%',
    frequency: key === 'gdp' ? 'Quarterly' : 'Monthly',
    step_label: key === 'gdp' ? 'quarter' : 'month',
    horizon,
    level: 0.8,
    history: [
      { date: '2026-10-01', value: 4.1 },
      { date: '2026-11-01', value: 4.2 },
    ],
    models: [
      model('naive', 4.2, 0, 0.2),
      model('drift', 4.25, -0.05, 0.21),
      model('ets', 4.3, 0.35, 0.13),
      model('arima', 4.28, 0.3, 0.14),
    ],
    best: 'ets',
    decomposition: {
      period: 12,
      trend_strength: 0.97,
      seasonal_strength: 0.08,
      points: [
        { date: '2026-10-01', trend: 4.1, seasonal: 0.01, remainder: -0.01 },
        { date: '2026-11-01', trend: 4.19, seasonal: 0.0, remainder: 0.01 },
      ],
    },
    as_of: '2026-12-22T21:00:00Z',
    source: 'fred-csv',
  }
}

export const forecastHandlers = [
  http.get('/api/forecast/stock/:symbol', ({ params, request }) => {
    const symbol = String(params.symbol)
    if (symbol === 'ZZZZ') {
      return HttpResponse.json({ detail: 'Unknown symbol: ZZZZ' }, { status: 404 })
    }
    const horizon = Number(new URL(request.url).searchParams.get('horizon') ?? 21)
    return HttpResponse.json(stockForecast(symbol, horizon))
  }),
  http.get('/api/forecast/econ/:key', ({ params, request }) => {
    const horizon = Number(new URL(request.url).searchParams.get('horizon') ?? 12)
    return HttpResponse.json(econForecast(String(params.key), horizon))
  }),
]
