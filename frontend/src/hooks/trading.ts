import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import * as api from '../api/trading'

const SECOND = 1000

/** Everything that changes when an order fills or the account resets. */
const ACCOUNT_KEYS = [['account'], ['portfolio'], ['orders'], ['transactions'], ['performance']]

export const useAccount = () => useQuery({ queryKey: ['account'], queryFn: api.fetchAccount })

export const usePortfolio = () =>
  useQuery({ queryKey: ['portfolio'], queryFn: api.fetchPortfolio, refetchInterval: 30 * SECOND })

/** Orders refresh every 30 s so queued orders flip to filled after the open. */
export const useOrders = () =>
  useQuery({ queryKey: ['orders'], queryFn: api.fetchOrders, refetchInterval: 30 * SECOND })

export const useTransactions = () =>
  useQuery({ queryKey: ['transactions'], queryFn: api.fetchTransactions })

/** Account return vs SPY. Snapshots only change once a day; the live point every few minutes. */
export const usePerformance = () =>
  useQuery({
    queryKey: ['performance'],
    queryFn: api.fetchPerformance,
    refetchInterval: 5 * 60 * SECOND,
  })

export const useWatchlists = () =>
  useQuery({ queryKey: ['watchlists'], queryFn: api.fetchWatchlists })

function useAccountMutation<TArgs, TResult>(fn: (args: TArgs) => Promise<TResult>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => ACCOUNT_KEYS.forEach((queryKey) => client.invalidateQueries({ queryKey })),
  })
}

export const usePlaceOrder = () => useAccountMutation(api.placeOrder)
export const useCancelOrder = () => useAccountMutation(api.cancelOrder)
export const useResetAccount = () => useAccountMutation(api.resetAccount)
export const useUpdateCommission = () => useAccountMutation(api.updateCommission)

function useWatchlistMutation<TArgs, TResult>(fn: (args: TArgs) => Promise<TResult>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => client.invalidateQueries({ queryKey: ['watchlists'] }),
  })
}

export const useCreateWatchlist = () => useWatchlistMutation(api.createWatchlist)
export const useRenameWatchlist = () =>
  useWatchlistMutation(({ id, name }: { id: number; name: string }) =>
    api.renameWatchlist(id, name),
  )
export const useDeleteWatchlist = () => useWatchlistMutation(api.deleteWatchlist)
export const useAddToWatchlist = () =>
  useWatchlistMutation(({ id, symbol }: { id: number; symbol: string }) =>
    api.addToWatchlist(id, symbol),
  )
export const useRemoveFromWatchlist = () =>
  useWatchlistMutation(({ id, symbol }: { id: number; symbol: string }) =>
    api.removeFromWatchlist(id, symbol),
  )
