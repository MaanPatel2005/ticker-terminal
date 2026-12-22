import { apiGet, apiSend } from './client'

/** Money arrives as exact decimal strings from the API; convert only for display. */
export type Money = string

export type OrderSide = 'buy' | 'sell'
export type OrderStatus = 'pending' | 'filled' | 'cancelled' | 'rejected'

export interface Account {
  cash: Money
  starting_cash: Money
  commission: Money
  created_at: string
  reset_at: string | null
}

export interface Order {
  id: number
  symbol: string
  side: OrderSide
  type: 'market'
  quantity: number
  status: OrderStatus
  reject_reason: string | null
  created_at: string
  filled_at: string | null
  fill_price: Money | null
  commission: Money | null
}

export interface Transaction {
  id: number
  order_id: number
  symbol: string
  side: OrderSide
  quantity: number
  price: Money
  commission: Money
  realized_pnl: Money | null
  cash_after: Money
  executed_at: string
}

export interface Position {
  symbol: string
  name: string | null
  quantity: number
  avg_cost: Money
  cost_basis: Money
  price: Money | null
  market_value: Money | null
  unrealized_pnl: Money | null
  unrealized_pnl_percent: Money | null
  day_change: Money | null
  day_change_percent: Money | null
}

export interface Portfolio {
  cash: Money
  starting_cash: Money
  positions_value: Money
  equity: Money
  total_return: Money
  total_return_percent: Money
  day_change: Money
  realized_pnl: Money
  buying_power: Money
  positions: Position[]
  prices_as_of: string | null
}

export interface Watchlist {
  id: number
  name: string
  symbols: string[]
}

export const fetchAccount = () => apiGet<Account>('/account')
export const fetchPortfolio = () => apiGet<Portfolio>('/portfolio')
export const fetchOrders = () => apiGet<Order[]>('/orders?limit=100')
export const fetchTransactions = () => apiGet<Transaction[]>('/transactions?limit=100')
export const fetchWatchlists = () => apiGet<Watchlist[]>('/watchlists')

export const placeOrder = (order: { symbol: string; side: OrderSide; quantity: number }) =>
  apiSend<Order>('POST', '/orders', { ...order, type: 'market' })
export const cancelOrder = (id: number) => apiSend<Order>('DELETE', `/orders/${id}`)
export const resetAccount = (startingCash: string) =>
  apiSend<Account>('POST', '/account/reset', { starting_cash: startingCash })
export const updateCommission = (commission: string) =>
  apiSend<Account>('PATCH', '/account/settings', { commission })

export const createWatchlist = (name: string) => apiSend<Watchlist>('POST', '/watchlists', { name })
export const renameWatchlist = (id: number, name: string) =>
  apiSend<Watchlist>('PATCH', `/watchlists/${id}`, { name })
export const deleteWatchlist = (id: number) => apiSend<void>('DELETE', `/watchlists/${id}`)
export const addToWatchlist = (id: number, symbol: string) =>
  apiSend<Watchlist>('POST', `/watchlists/${id}/items`, { symbol })
export const removeFromWatchlist = (id: number, symbol: string) =>
  apiSend<Watchlist>('DELETE', `/watchlists/${id}/items/${encodeURIComponent(symbol)}`)
