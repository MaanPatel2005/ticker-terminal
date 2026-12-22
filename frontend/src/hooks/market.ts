import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { ApiError } from '../api/client'
import { fetchHistory, fetchQuote, fetchQuotes, searchSymbols } from '../api/market'
import type { Range } from '../components/ranges'

/** Don't retry "not found" or bad requests; retry server/network errors twice. */
function retry(failureCount: number, error: Error): boolean {
  if (error instanceof ApiError && error.status < 500) return false
  return failureCount < 2
}

export function useSymbolSearch(query: string) {
  const q = query.trim()
  return useQuery({
    queryKey: ['search', q.toLowerCase()],
    queryFn: () => searchSymbols(q),
    enabled: q.length > 0,
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
  })
}

export function useQuote(symbol: string) {
  return useQuery({
    queryKey: ['quote', symbol],
    queryFn: () => fetchQuote(symbol),
    refetchInterval: 30_000,
    retry,
  })
}

/** The API accepts at most this many symbols per batch request. */
export const MAX_BATCH = 25

/** Quotes for any number of symbols, fetched in batches of 25 and returned in input order. */
export async function fetchQuotesBatched(symbols: string[]) {
  const batches: string[][] = []
  for (let i = 0; i < symbols.length; i += MAX_BATCH) batches.push(symbols.slice(i, i + MAX_BATCH))
  const results = (await Promise.all(batches.map(fetchQuotes))).flat()
  const bySymbol = new Map(results.map((q) => [q.symbol, q]))
  return symbols.flatMap((s) => bySymbol.get(s) ?? [])
}

export function useQuotes(symbols: string[]) {
  return useQuery({
    queryKey: ['quotes', symbols.join(',')],
    queryFn: () => fetchQuotesBatched(symbols),
    enabled: symbols.length > 0,
    refetchInterval: 60_000,
    retry,
  })
}

export function useHistory(symbol: string, range: Range, indicators: string[]) {
  const intradayToday = range === '1D'
  return useQuery({
    queryKey: ['history', symbol, range, [...indicators].sort().join(',')],
    queryFn: () => fetchHistory(symbol, range, indicators),
    staleTime: intradayToday ? 60_000 : 5 * 60_000,
    refetchInterval: intradayToday ? 60_000 : false,
    placeholderData: keepPreviousData,
    retry,
  })
}
