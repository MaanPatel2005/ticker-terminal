import type { History, Quote, SymbolInfo } from '../api/market'

export const SYMBOLS: SymbolInfo[] = [
  { symbol: 'AAPL', name: 'Apple Inc.', type: 'stock', category: 'Information Technology' },
  { symbol: 'AMZN', name: 'Amazon', type: 'stock', category: 'Consumer Discretionary' },
  { symbol: 'SPY', name: 'SPDR S&P 500 ETF Trust', type: 'etf', category: 'Broad market' },
]

export function makeQuote(symbol: string, overrides: Partial<Quote> = {}): Quote {
  return {
    symbol,
    name: SYMBOLS.find((s) => s.symbol === symbol)?.name ?? `${symbol} Corp`,
    price: 200,
    change: 2,
    change_percent: 1.01,
    previous_close: 198,
    open: 199,
    day_high: 201,
    day_low: 197.5,
    volume: 38_700_000,
    market_cap: 4.97e12,
    year_high: 260,
    year_low: 160,
    currency: 'USD',
    as_of: '2026-06-15T19:55:00Z',
    source: 'yfinance',
    delayed: true,
    stale: false,
    ...overrides,
  }
}

export function makeHistory(symbol: string, range = '1D'): History {
  const start = 1781530200
  return {
    symbol,
    range,
    interval: '5m',
    bars: [195, 197, 199, 200].map((close, i) => ({
      time: start + i * 300,
      open: close - 1,
      high: close + 1,
      low: close - 2,
      close,
      volume: 1000,
    })),
    indicators: {},
    source: 'yfinance',
    stale: false,
  }
}
