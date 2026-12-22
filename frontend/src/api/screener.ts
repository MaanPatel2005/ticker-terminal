import { apiGet, apiSend } from './client'

export type ScreenerField =
  | 'price'
  | 'market_cap'
  | 'pe_ratio'
  | 'forward_pe'
  | 'dividend_yield'
  | 'beta'
  | 'avg_volume'
  | 'change_1d'
  | 'change_1w'
  | 'change_1m'
  | 'change_3m'
  | 'change_ytd'
  | 'change_1y'
  | 'from_high'

export type SortField = 'symbol' | 'name' | 'sector' | ScreenerField

export interface Range {
  min?: number | null
  max?: number | null
}

export interface ScreenerFilters {
  sectors: string[]
  ranges: Partial<Record<ScreenerField, Range>>
}

export interface ScreenerQuery extends ScreenerFilters {
  sort: SortField
  descending: boolean
  limit: number
  offset?: number
}

export interface ScreenerRow {
  symbol: string
  name: string
  sector: string
  price: number
  market_cap: number | null
  pe_ratio: number | null
  forward_pe: number | null
  dividend_yield: number | null
  beta: number | null
  avg_volume: number | null
  change_1d: number | null
  change_1w: number | null
  change_1m: number | null
  change_3m: number | null
  change_ytd: number | null
  change_1y: number | null
  high_52w: number | null
  low_52w: number | null
  from_high: number | null
}

export interface ScreenerResult {
  as_of: string | null
  total: number
  rows: ScreenerRow[]
}

export interface ScreenerStatus {
  as_of: string | null
  count: number
  building: boolean
  last_error: string | null
}

export interface SavedScreen {
  id: number
  name: string
  filters: ScreenerFilters
  created_at: string
}

export const fetchScreenerStatus = () => apiGet<ScreenerStatus>('/screener/status')
export const fetchScreenerSectors = () => apiGet<string[]>('/screener/sectors')
export const runScreener = (query: ScreenerQuery) =>
  apiSend<ScreenerResult>('POST', '/screener/query', query)
export const refreshScreener = () => apiSend<ScreenerStatus>('POST', '/screener/refresh')
export const fetchSavedScreens = () => apiGet<SavedScreen[]>('/screener/saved')
export const saveScreen = (name: string, filters: ScreenerFilters) =>
  apiSend<SavedScreen>('POST', '/screener/saved', { name, filters })
export const deleteSavedScreen = (id: number) => apiSend<void>('DELETE', '/screener/saved/' + id)
