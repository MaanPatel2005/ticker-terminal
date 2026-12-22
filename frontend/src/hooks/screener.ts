import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import * as api from '../api/screener'
import type { ScreenerFilters, ScreenerQuery } from '../api/screener'

/** Polls quickly while a rebuild runs, slowly otherwise. */
export const useScreenerStatus = () =>
  useQuery({
    queryKey: ['screener-status'],
    queryFn: api.fetchScreenerStatus,
    refetchInterval: (query) => (query.state.data?.building ? 3000 : 60_000),
  })

export const useScreenerSectors = (enabled: boolean) =>
  useQuery({ queryKey: ['screener-sectors'], queryFn: api.fetchScreenerSectors, enabled })

/** Runs the screen. `dataVersion` changes when a rebuild finishes, refreshing results. */
export const useScreener = (query: ScreenerQuery, dataVersion: string | null) =>
  useQuery({
    queryKey: ['screener', query, dataVersion],
    queryFn: () => api.runScreener(query),
    placeholderData: keepPreviousData,
    enabled: dataVersion != null,
  })

export const useRefreshScreener = () => {
  const client = useQueryClient()
  return useMutation({
    mutationFn: api.refreshScreener,
    onSuccess: (status) => client.setQueryData(['screener-status'], status),
  })
}

export const useSavedScreens = () =>
  useQuery({ queryKey: ['saved-screens'], queryFn: api.fetchSavedScreens })

export const useSaveScreen = () => {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ name, filters }: { name: string; filters: ScreenerFilters }) =>
      api.saveScreen(name, filters),
    onSuccess: () => client.invalidateQueries({ queryKey: ['saved-screens'] }),
  })
}

export const useDeleteSavedScreen = () => {
  const client = useQueryClient()
  return useMutation({
    mutationFn: api.deleteSavedScreen,
    onSuccess: () => client.invalidateQueries({ queryKey: ['saved-screens'] }),
  })
}
