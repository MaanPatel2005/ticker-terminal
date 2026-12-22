import { apiGet } from './client'

export type StatementKind = 'income' | 'balance' | 'cashflow'
export type PeriodKind = 'annual' | 'quarterly'

export interface CompanyStats {
  pe_ratio: number | null
  forward_pe: number | null
  eps: number | null
  dividend_yield: number | null
  beta: number | null
  avg_volume: number | null
  shares_outstanding: number | null
  expense_ratio: number | null
  fund_assets: number | null
}

export interface CompanyProfile {
  symbol: string
  name: string
  type: 'stock' | 'etf'
  sector: string | null
  industry: string | null
  category: string | null
  employees: number | null
  website: string | null
  headquarters: string | null
  description: string | null
  stats: CompanyStats
  source: string
  stale: boolean
}

export interface StatementRow {
  key: string
  label: string
  per_share: boolean
  values: (number | null)[]
}

export interface FinancialStatement {
  symbol: string
  statement: StatementKind
  period: PeriodKind
  currency: string
  periods: { end: string; label: string }[]
  rows: StatementRow[]
  source: string
  stale: boolean
}

export interface NewsItem {
  id: string
  headline: string
  source: string
  url: string
  published_at: string
  summary: string | null
}

export function fetchProfile(symbol: string): Promise<CompanyProfile> {
  return apiGet(`/company/${encodeURIComponent(symbol)}/profile`)
}

export function fetchFinancials(
  symbol: string,
  statement: StatementKind,
  period: PeriodKind,
): Promise<FinancialStatement> {
  return apiGet(
    `/company/${encodeURIComponent(symbol)}/financials?statement=${statement}&period=${period}`,
  )
}

export function fetchNews(symbol: string | null, limit = 10): Promise<NewsItem[]> {
  const params = new URLSearchParams({ limit: String(limit) })
  if (symbol) params.set('symbol', symbol)
  return apiGet(`/news?${params}`)
}
