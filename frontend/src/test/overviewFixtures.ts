import type {
  EconSeries,
  MarketSnapshot,
  MarketStatus,
  SectorPerformance,
  StockMove,
  YieldCurves,
} from '../api/overview'
import { makeQuote } from './fixtures'

export const STATUS: MarketStatus = {
  state: 'open',
  is_open: true,
  now: new Date().toISOString(),
  next_open: new Date(Date.now() + 20 * 3_600_000).toISOString(),
  next_close: new Date(Date.now() + 2 * 3_600_000 + 10 * 60_000).toISOString(),
  early_close: false,
}

export const INDICES = [
  makeQuote('^GSPC', { name: 'S&P 500', price: 7349.16, change: 47.8, change_percent: 0.66 }),
  makeQuote('^VIX', {
    name: 'Cboe Volatility Index (VIX)',
    price: 17,
    change: -0.4,
    change_percent: -2.24,
  }),
]

const move = (symbol: string, sector: string, change: number, volume = 1_000_000): StockMove => ({
  symbol,
  name: `${symbol} Inc.`,
  sector,
  price: 100,
  change_percent: change,
  volume,
})

export const SNAPSHOT: MarketSnapshot = {
  as_of: new Date().toISOString(),
  session_date: '2026-12-21',
  refreshing: false,
  breadth: { advancers: 305, decliners: 197, unchanged: 1 },
  gainers: [move('CSGP', 'Real Estate', 8.77), move('AAPL', 'Information Technology', 1.26)],
  losers: [move('TSLA', 'Consumer Discretionary', -0.24)],
  most_active: [move('NVDA', 'Information Technology', 0.11, 210_000_000)],
  stocks: [
    move('AAPL', 'Information Technology', 1.26),
    move('MSFT', 'Information Technology', 4.5),
    move('NVDA', 'Information Technology', 0),
    move('TSLA', 'Consumer Discretionary', -0.24),
  ],
}

export const SECTORS: SectorPerformance[] = [
  {
    symbol: 'XLK',
    name: 'Technology',
    price: 300,
    returns: { '1D': 0.34, '1W': 10.22, '1M': 5.08, YTD: 17.7 },
  },
  {
    symbol: 'XLF',
    name: 'Financials',
    price: 50,
    returns: { '1D': -0.46, '1W': 2.8, '1M': -0.75, YTD: 1.95 },
  },
  {
    symbol: 'XLE',
    name: 'Energy',
    price: 90,
    returns: { '1D': 0.1, '1W': -1, '1M': 1, YTD: null },
  },
]

const series = (
  id: EconSeries['id'],
  title: string,
  units: string,
  values: number[],
  frequency = 'Monthly',
): EconSeries => {
  const points = values.map((value, i) => ({
    date: `2026-${String(i + 1).padStart(2, '0')}-01`,
    value,
  }))
  return {
    id,
    title,
    units,
    frequency,
    points,
    latest: points.at(-1) ?? null,
    previous: points.at(-2) ?? null,
    source: 'fred-csv',
  }
}

export const ECON: EconSeries[] = [
  series('fed_funds', 'Fed funds rate', '%', [4.0, 3.88]),
  series('cpi', 'Inflation (CPI, year over year)', '%', [3.5, 3.73]),
  series('unemployment', 'Unemployment rate', '%', [4.1, 4.0]),
  series('gdp', 'Real GDP growth (annualized)', '%', [3.9, 4.3], 'Quarterly'),
  series('treasury_10y', '10-year Treasury yield', '%', [4.9, 4.98], 'Daily'),
  series('spread_10y2y', '10-year minus 2-year spread', 'pts', [0.2, -0.16], 'Daily'),
]

export const CURVES: YieldCurves = {
  source: 'fred-csv',
  curves: [
    ['Latest', '2026-12-18', [4.31, 4.42, 4.61, 4.74, 4.81, 4.82, 4.98, 5.37]],
    ['1 month ago', '2026-11-18', [4.1, 4.34, 4.43, 4.62, 4.8, 4.89, 5.07, 5.41]],
    ['1 year ago', '2025-12-18', [3.71, 3.62, 3.58, 3.49, 3.46, 3.66, 4.12, 4.8]],
  ].map(([label, date, values]) => ({
    label: label as string,
    date: date as string,
    points: ['1M', '3M', '6M', '1Y', '2Y', '5Y', '10Y', '30Y'].map((tenor, i) => ({
      tenor,
      months: [1, 3, 6, 12, 24, 60, 120, 360][i],
      value: (values as number[])[i],
    })),
  })),
}
