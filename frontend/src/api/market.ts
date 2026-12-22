import { apiGet } from './client'

export interface SymbolInfo {
  symbol: string
  name: string
  type: 'stock' | 'etf'
  category: string
}

export interface Quote {
  symbol: string
  name: string | null
  price: number
  change: number
  change_percent: number
  previous_close: number | null
  open: number | null
  day_high: number | null
  day_low: number | null
  volume: number | null
  market_cap: number | null
  year_high: number | null
  year_low: number | null
  currency: string
  as_of: string
  source: string
  delayed: boolean
  stale: boolean
}

export interface Bar {
  time: number
  open: number
  high: number
  low: number
  close: number
  volume: number
}

export interface Point {
  time: number
  value: number
}

export interface History {
  symbol: string
  range: string
  interval: string
  bars: Bar[]
  indicators: Record<string, Point[]>
  source: string
  stale: boolean
}

export function searchSymbols(query: string): Promise<SymbolInfo[]> {
  return apiGet(`/search?q=${encodeURIComponent(query)}&limit=8`)
}

export function fetchQuote(symbol: string): Promise<Quote> {
  return apiGet(`/quotes/${encodeURIComponent(symbol)}`)
}

export function fetchQuotes(symbols: string[]): Promise<Quote[]> {
  return apiGet(`/quotes?symbols=${encodeURIComponent(symbols.join(','))}`)
}

export function fetchHistory(
  symbol: string,
  range: string,
  indicators: string[],
): Promise<History> {
  const params = new URLSearchParams({ range })
  if (indicators.length) params.set('indicators', indicators.join(','))
  return apiGet(`/history/${encodeURIComponent(symbol)}?${params}`)
}
