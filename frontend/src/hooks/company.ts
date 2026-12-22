import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { ApiError } from '../api/client'
import { fetchFinancials, fetchNews, fetchProfile } from '../api/company'
import type { PeriodKind, StatementKind } from '../api/company'

function retry(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status < 500) return false
  return failureCount < 1
}

const HOUR = 60 * 60_000

export function useProfile(symbol: string) {
  return useQuery({
    queryKey: ['profile', symbol],
    queryFn: () => fetchProfile(symbol),
    staleTime: 6 * HOUR,
    retry,
  })
}

export function useFinancials(
  symbol: string,
  statement: StatementKind,
  period: PeriodKind,
  enabled = true,
) {
  return useQuery({
    queryKey: ['financials', symbol, statement, period],
    queryFn: () => fetchFinancials(symbol, statement, period),
    staleTime: 6 * HOUR,
    placeholderData: keepPreviousData,
    enabled,
    retry,
  })
}

export function useNews(symbol: string | null, limit = 10) {
  return useQuery({
    queryKey: ['news', symbol ?? 'market', limit],
    queryFn: () => fetchNews(symbol, limit),
    staleTime: 5 * 60_000,
    refetchInterval: 5 * 60_000,
    retry,
  })
}
