import { apiGet } from './client'
import type { Quote } from './market'

export type SessionState = 'pre' | 'open' | 'post' | 'closed'

export interface MarketStatus {
  state: SessionState
  is_open: boolean
  now: string
  next_open: string | null
  next_close: string | null
  early_close: boolean
}

export type SectorPeriod = '1D' | '1W' | '1M' | 'YTD'

export interface SectorPerformance {
  symbol: string
  name: string
  price: number
  returns: Record<SectorPeriod, number | null>
}

export interface StockMove {
  symbol: string
  name: string
  sector: string
  price: number
  change_percent: number
  volume: number
}

export interface MarketSnapshot {
  as_of: string
  session_date: string
  refreshing: boolean
  breadth: { advancers: number; decliners: number; unchanged: number }
  gainers: StockMove[]
  losers: StockMove[]
  most_active: StockMove[]
  stocks: StockMove[]
}

export interface EconPoint {
  date: string
  value: number
}

export type EconKey = 'fed_funds' | 'cpi' | 'unemployment' | 'gdp' | 'treasury_10y' | 'spread_10y2y'

export interface EconSeries {
  id: EconKey
  title: string
  units: string
  frequency: string
  points: EconPoint[]
  latest: EconPoint | null
  previous: EconPoint | null
  source: string
}

export interface YieldCurves {
  curves: {
    label: string
    date: string
    points: { tenor: string; months: number; value: number | null }[]
  }[]
  source: string
}

export const fetchStatus = () => apiGet<MarketStatus>('/market/status')
export const fetchIndices = () => apiGet<Quote[]>('/market/indices')
export const fetchSectors = () => apiGet<SectorPerformance[]>('/market/sectors')
export const fetchSnapshot = () => apiGet<MarketSnapshot>('/market/snapshot')
export const fetchEconOverview = () => apiGet<EconSeries[]>('/econ/overview')
export const fetchEconSeries = (key: EconKey, years: number) =>
  apiGet<EconSeries>(`/econ/series/${key}?years=${years}`)
export const fetchYieldCurves = () => apiGet<YieldCurves>('/econ/yield-curve')
