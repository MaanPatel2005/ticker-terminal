import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  type EconKey,
  fetchEconOverview,
  fetchEconSeries,
  fetchIndices,
  fetchSectors,
  fetchSnapshot,
  fetchStatus,
  fetchYieldCurves,
} from '../api/overview'

const MINUTE = 60_000

export const useMarketStatus = () =>
  useQuery({ queryKey: ['market-status'], queryFn: fetchStatus, refetchInterval: 5 * MINUTE })

export const useIndices = () =>
  useQuery({ queryKey: ['indices'], queryFn: fetchIndices, refetchInterval: MINUTE })

/** Refreshes every 15 minutes so rankings follow the trading day on an open page. */
export const SECTORS_REFRESH_MS = 15 * MINUTE

export const useSectors = () =>
  useQuery({
    queryKey: ['sectors'],
    queryFn: fetchSectors,
    staleTime: SECTORS_REFRESH_MS,
    refetchInterval: SECTORS_REFRESH_MS,
  })

/** The first snapshot takes ~15 s to build on the server, after that it is instant. */
export const useSnapshot = () =>
  useQuery({ queryKey: ['snapshot'], queryFn: fetchSnapshot, refetchInterval: 5 * MINUTE })

export const useEconOverview = () =>
  useQuery({ queryKey: ['econ-overview'], queryFn: fetchEconOverview, staleTime: 60 * MINUTE })

export const useEconSeries = (key: EconKey, years: number) =>
  useQuery({
    queryKey: ['econ-series', key, years],
    queryFn: () => fetchEconSeries(key, years),
    staleTime: 60 * MINUTE,
    placeholderData: keepPreviousData,
  })

export const useYieldCurves = () =>
  useQuery({ queryKey: ['yield-curve'], queryFn: fetchYieldCurves, staleTime: 60 * MINUTE })
