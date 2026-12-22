import { http, HttpResponse } from 'msw'

import type { Account, Order, Performance, Portfolio, Transaction, Watchlist } from '../api/trading'

/** A tiny in-memory paper account behind the fake API. Reset after every test. */
interface Store {
  account: Account
  orders: Order[]
  transactions: Transaction[]
  watchlists: Watchlist[]
  positions: Portfolio['positions']
  marketOpen: boolean
  performance: Performance
  /** The body of the most recent POST /api/orders, for tests to inspect. */
  lastOrderRequest?: Record<string, unknown>
}

const fresh = (): Store => ({
  account: {
    cash: '100000',
    starting_cash: '100000',
    commission: '1.00',
    created_at: '2026-06-01T00:00:00Z',
    reset_at: null,
  },
  orders: [],
  transactions: [],
  watchlists: [
    { id: 1, name: 'Watchlist', symbols: ['SPY', 'AAPL'] },
    { id: 2, name: 'Ideas', symbols: [] },
  ],
  positions: [],
  marketOpen: true,
  performance: {
    benchmark: 'SPY',
    start: '2026-06-10T12:00:00Z',
    starting_cash: '100000',
    points: [
      { date: '2026-06-10', equity: '100000.00', account_return: '0.00', benchmark_return: '0.00' },
      { date: '2026-06-12', equity: '102000.00', account_return: '2.00', benchmark_return: '1.25' },
      { date: '2026-06-15', equity: '102500.00', account_return: '2.50', benchmark_return: null },
    ],
    account_return: '2.50',
    benchmark_return: '1.25',
  },
})

export let store = fresh()
export const resetTradingStore = () => {
  store = fresh()
}

const PRICE = 200

function portfolio(): Portfolio {
  const value = store.positions.reduce((sum, p) => sum + p.quantity * PRICE, 0)
  const equity = Number(store.account.cash) + value
  return {
    cash: store.account.cash,
    starting_cash: store.account.starting_cash,
    positions_value: value.toFixed(2),
    equity: equity.toFixed(2),
    total_return: (equity - Number(store.account.starting_cash)).toFixed(2),
    total_return_percent: '0.00',
    day_change: '20.00',
    day_change_complete: true,
    realized_pnl: '0.00',
    short_collateral: '0.00',
    buying_power: store.account.cash,
    positions: store.positions,
    prices_as_of: '2026-06-15T19:55:00Z',
  }
}

export const tradingHandlers = [
  http.get('/api/account', () => HttpResponse.json(store.account)),
  http.get('/api/portfolio', () => HttpResponse.json(portfolio())),
  http.get('/api/orders', () => HttpResponse.json([...store.orders].reverse())),
  http.get('/api/transactions', () => HttpResponse.json(store.transactions)),
  http.post('/api/orders', async ({ request }) => {
    const body = (await request.json()) as {
      symbol: string
      side: Order['side']
      quantity: number
      type: Order['type']
      limit_price?: string
      stop_price?: string
      time_in_force?: Order['time_in_force']
    }
    store.lastOrderRequest = body
    const owned = store.positions.find((p) => p.symbol === body.symbol)?.quantity ?? 0
    if (body.side === 'sell' && body.quantity > owned) {
      return HttpResponse.json(
        { detail: `You can sell at most ${owned} shares of ${body.symbol}.` },
        { status: 422 },
      )
    }
    // Market orders fill while the market is open; limit and stop orders wait.
    const filled = store.marketOpen && body.type === 'market'
    const order: Order = {
      id: store.orders.length + 1,
      symbol: body.symbol,
      side: body.side,
      type: body.type,
      quantity: body.quantity,
      limit_price: body.limit_price ?? null,
      stop_price: body.stop_price ?? null,
      time_in_force: body.time_in_force ?? 'day',
      status: filled ? 'filled' : 'pending',
      reject_reason: null,
      created_at: new Date().toISOString(),
      expires_at: null,
      triggered_at: null,
      filled_at: filled ? new Date().toISOString() : null,
      fill_price: filled ? String(PRICE) : null,
      commission: filled ? '1.00' : null,
    }
    store.orders.push(order)
    if (filled && body.side === 'buy') {
      store.account.cash = (Number(store.account.cash) - PRICE * body.quantity - 1).toFixed(2)
      store.positions.push({
        symbol: body.symbol,
        name: `${body.symbol} Inc.`,
        side: 'long',
        quantity: body.quantity,
        avg_cost: String(PRICE),
        cost_basis: String(PRICE * body.quantity),
        price: String(PRICE),
        market_value: String(PRICE * body.quantity),
        unrealized_pnl: '0.00',
        unrealized_pnl_percent: '0.00',
        day_change: '10.00',
        day_change_percent: '0.50',
      })
      store.transactions.push({
        id: store.transactions.length + 1,
        order_id: order.id,
        symbol: body.symbol,
        side: 'buy',
        quantity: body.quantity,
        price: String(PRICE),
        commission: '1.00',
        realized_pnl: null,
        cash_after: store.account.cash,
        executed_at: new Date().toISOString(),
      })
    }
    return HttpResponse.json(order, { status: 201 })
  }),
  http.delete('/api/orders/:id', ({ params }) => {
    const order = store.orders.find((o) => o.id === Number(params.id))
    if (!order) return HttpResponse.json({ detail: 'not found' }, { status: 404 })
    order.status = 'cancelled'
    return HttpResponse.json(order)
  }),
  http.patch('/api/account/settings', async ({ request }) => {
    const body = (await request.json()) as { commission: string }
    if (Number(body.commission) > 50) {
      return HttpResponse.json(
        { detail: [{ msg: 'Input should be less than or equal to 50' }] },
        { status: 422 },
      )
    }
    store.account.commission = Number(body.commission).toFixed(2)
    return HttpResponse.json(store.account)
  }),
  http.post('/api/account/reset', async ({ request }) => {
    const body = (await request.json()) as { starting_cash: string }
    const cash = Number(body.starting_cash).toFixed(2)
    store = { ...fresh(), watchlists: store.watchlists }
    store.account.cash = store.account.starting_cash = cash
    return HttpResponse.json(store.account)
  }),
  http.get('/api/performance', () => HttpResponse.json(store.performance)),
  http.get('/api/watchlists', () => HttpResponse.json(store.watchlists)),
  http.post('/api/watchlists', async ({ request }) => {
    const { name } = (await request.json()) as { name: string }
    const list = { id: Math.max(0, ...store.watchlists.map((w) => w.id)) + 1, name, symbols: [] }
    store.watchlists.push(list)
    return HttpResponse.json(list, { status: 201 })
  }),
  http.patch('/api/watchlists/:id', async ({ params, request }) => {
    const list = store.watchlists.find((w) => w.id === Number(params.id))!
    list.name = ((await request.json()) as { name: string }).name
    return HttpResponse.json(list)
  }),
  http.delete('/api/watchlists/:id', ({ params }) => {
    store.watchlists = store.watchlists.filter((w) => w.id !== Number(params.id))
    return new HttpResponse(null, { status: 204 })
  }),
  http.post('/api/watchlists/:id/items', async ({ params, request }) => {
    const list = store.watchlists.find((w) => w.id === Number(params.id))!
    const { symbol } = (await request.json()) as { symbol: string }
    if (!list.symbols.includes(symbol)) list.symbols.push(symbol)
    return HttpResponse.json(list)
  }),
  http.delete('/api/watchlists/:id/items/:symbol', ({ params }) => {
    const list = store.watchlists.find((w) => w.id === Number(params.id))!
    list.symbols = list.symbols.filter((s) => s !== params.symbol)
    return HttpResponse.json(list)
  }),
]
