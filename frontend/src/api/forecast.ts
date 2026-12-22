import { apiGet } from './client'
import type { EconKey } from './overview'

export type ModelKey = 'naive' | 'drift' | 'ets' | 'arima'

export interface ValuePoint {
  date: string
  value: number
}

export interface ForecastPoint {
  date: string
  mean: number
  lower: number
  upper: number
}

export interface BacktestScore {
  mae: number | null
  rmse: number | null
  mape: number | null
  coverage: number | null
  /** 1 − MAE ÷ naive MAE. Above zero beats the naive forecast. */
  skill: number | null
  origins: number
}

export interface ModelForecast {
  key: ModelKey
  name: string
  details: string
  forecast: ForecastPoint[]
  backtest: BacktestScore
}

export interface DecompositionPoint {
  date: string
  trend: number
  seasonal: number
  remainder: number
}

export interface Decomposition {
  period: number
  trend_strength: number
  seasonal_strength: number
  points: DecompositionPoint[]
}

export interface ForecastResult {
  kind: 'stock' | 'econ'
  id: string
  title: string
  units: string
  frequency: string
  step_label: string
  horizon: number
  level: number
  history: ValuePoint[]
  models: ModelForecast[]
  best: ModelKey | null
  decomposition: Decomposition | null
  as_of: string
  source: string
}

export const fetchStockForecast = (symbol: string, horizon: number) =>
  apiGet<ForecastResult>(
    `/forecast/stock/${encodeURIComponent(symbol)}?horizon=${encodeURIComponent(horizon)}`,
  )

export const fetchEconForecast = (key: EconKey, horizon: number) =>
  apiGet<ForecastResult>(`/forecast/econ/${key}?horizon=${encodeURIComponent(horizon)}`)
