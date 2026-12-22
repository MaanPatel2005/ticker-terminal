import type { CompanyProfile, FinancialStatement, NewsItem } from '../api/company'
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

export function makeProfile(symbol: string): CompanyProfile {
  const etf = symbol === 'SPY'
  return {
    symbol,
    name: SYMBOLS.find((s) => s.symbol === symbol)?.name ?? `${symbol} Corp`,
    type: etf ? 'etf' : 'stock',
    sector: etf ? null : 'Technology',
    industry: etf ? null : 'Consumer Electronics',
    category: etf ? 'Large Blend' : null,
    employees: etf ? null : 167000,
    website: 'https://www.example.com/',
    headquarters: etf ? null : 'Cupertino, CA, United States',
    description: 'Makes phones and computers. '.repeat(20),
    stats: {
      pe_ratio: 38.09,
      forward_pe: 32.35,
      eps: 8.98,
      dividend_yield: 0.33,
      beta: 1.07,
      avg_volume: 44_458_995,
      shares_outstanding: 14_532_182_000,
      expense_ratio: etf ? 0.0945 : null,
      fund_assets: etf ? 7.8e11 : null,
    },
    source: 'yfinance',
    stale: false,
  }
}

export function makeStatement(
  symbol: string,
  statement: FinancialStatement['statement'] = 'income',
  period: FinancialStatement['period'] = 'annual',
): FinancialStatement {
  const labels = period === 'annual' ? ['Sep 2026', 'Sep 2025'] : ['Sep 2026', 'Jun 2026']
  const rows =
    statement === 'cashflow'
      ? [
          {
            key: 'operating_cash_flow',
            label: 'Operating cash flow',
            per_share: false,
            values: [145.1e9, 111.5e9],
          },
          {
            key: 'capex',
            label: 'Capital expenditures',
            per_share: false,
            values: [-9.04e9, null],
          },
        ]
      : [
          { key: 'revenue', label: 'Revenue', per_share: false, values: [416.2e9, 391.0e9] },
          { key: 'eps_diluted', label: 'EPS (diluted)', per_share: true, values: [7.46, null] },
        ]
  return {
    symbol,
    statement,
    period,
    currency: 'USD',
    periods: labels.map((label, i) => ({ end: `2026-0${9 - i * 3}-30`, label })),
    rows,
    source: 'sec-edgar',
    stale: false,
  }
}

export function makeNews(prefix: string, count = 3): NewsItem[] {
  return Array.from({ length: count }, (_, i) => ({
    id: `${prefix}-${i}`,
    headline: `${prefix} headline ${i}`,
    source: 'Reuters',
    url: `https://example.com/${prefix}/${i}`,
    published_at: new Date(Date.now() - (i + 1) * 3_600_000).toISOString(),
    summary: null,
  }))
}
