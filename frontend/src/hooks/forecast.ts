import { keepPreviousData, useQuery } from '@tanstack/react-query'

import { fetchEconForecast, fetchStockForecast } from '../api/forecast'
import type { EconKey } from '../api/overview'

// The server caches forecasts for an hour; models only change with new data.
const STALE_MS = 30 * 60_000

export const useStockForecast = (symbol: string | null, horizon: number) =>
  useQuery({
    queryKey: ['forecast', 'stock', symbol, horizon],
    queryFn: () => fetchStockForecast(symbol!, horizon),
    enabled: !!symbol,
    staleTime: STALE_MS,
    placeholderData: keepPreviousData,
    retry: false,
  })

export const useEconForecast = (key: EconKey | null, horizon: number) =>
  useQuery({
    queryKey: ['forecast', 'econ', key, horizon],
    queryFn: () => fetchEconForecast(key!, horizon),
    enabled: !!key,
    staleTime: STALE_MS,
    placeholderData: keepPreviousData,
    retry: false,
  })
