import { http, HttpResponse } from 'msw'

import type { SavedScreen, ScreenerQuery, ScreenerRow, ScreenerStatus } from '../api/screener'

/** A fake screener over five stocks, with real filtering and sorting. Reset after each test. */
const row = (symbol: string, sector: string, values: Partial<ScreenerRow>): ScreenerRow => ({
  symbol,
  name: symbol + ' Inc.',
  sector,
  price: 100,
  market_cap: 1e11,
  pe_ratio: 20,
  forward_pe: 18,
  dividend_yield: null,
  beta: 1,
  avg_volume: 5e6,
  change_1d: 0.5,
  change_1w: 1,
  change_1m: 2,
  change_3m: 5,
  change_ytd: 10,
  change_1y: 15,
  high_52w: 110,
  low_52w: 80,
  from_high: -9.09,
  ...values,
})

const ROWS: ScreenerRow[] = [
  row('AAPL', 'Information Technology', { market_cap: 5e12, pe_ratio: 38, change_1d: 1.26 }),
  row('MSFT', 'Information Technology', { market_cap: 3.4e12, pe_ratio: 32, dividend_yield: 0.7 }),
  row('JPM', 'Financials', { market_cap: 7e11, pe_ratio: 12, dividend_yield: 2.1 }),
  row('VZ', 'Communication Services', { market_cap: 1.8e11, pe_ratio: 9, dividend_yield: 6.2 }),
  row('XOM', 'Energy', { market_cap: 4.6e11, pe_ratio: 14, dividend_yield: 3.4, change_1d: -1.1 }),
]

interface Store {
  status: ScreenerStatus
  saved: SavedScreen[]
  lastQuery: ScreenerQuery | null
}

const fresh = (): Store => ({
  status: { as_of: '2026-06-15T21:15:00Z', count: ROWS.length, building: false, last_error: null },
  saved: [],
  lastQuery: null,
})

export let screenerStore = fresh()
export const resetScreenerStore = () => {
  screenerStore = fresh()
}

function run(q: ScreenerQuery) {
  let rows = ROWS.filter((r) => !q.sectors.length || q.sectors.includes(r.sector))
  for (const [field, range] of Object.entries(q.ranges)) {
    rows = rows.filter((r) => {
      const v = r[field as keyof ScreenerRow] as number | null
      if (range?.min != null && (v == null || v < range.min)) return false
      if (range?.max != null && (v == null || v > range.max)) return false
      return true
    })
  }
  const key = q.sort as keyof ScreenerRow
  rows = [...rows].sort((a, b) => {
    const x = a[key]
    const y = b[key]
    if (x == null) return 1
    if (y == null) return -1
    const order = x < y ? -1 : x > y ? 1 : 0
    return q.descending ? -order : order
  })
  return { as_of: screenerStore.status.as_of, total: rows.length, rows: rows.slice(0, q.limit) }
}

export const screenerHandlers = [
  http.get('/api/screener/status', () => HttpResponse.json(screenerStore.status)),
  http.get('/api/screener/sectors', () =>
    HttpResponse.json([...new Set(ROWS.map((r) => r.sector))].sort()),
  ),
  http.post('/api/screener/query', async ({ request }) => {
    const query = (await request.json()) as ScreenerQuery
    screenerStore.lastQuery = query
    return HttpResponse.json(run(query))
  }),
  http.post('/api/screener/refresh', () => {
    screenerStore.status = { ...screenerStore.status, building: true }
    return HttpResponse.json(screenerStore.status, { status: 202 })
  }),
  http.get('/api/screener/saved', () => HttpResponse.json(screenerStore.saved)),
  http.post('/api/screener/saved', async ({ request }) => {
    const body = (await request.json()) as Pick<SavedScreen, 'name' | 'filters'>
    const screen = {
      ...body,
      id: screenerStore.saved.length + 1,
      created_at: '2026-06-15T00:00:00Z',
    }
    screenerStore.saved.push(screen)
    return HttpResponse.json(screen, { status: 201 })
  }),
  http.delete('/api/screener/saved/:id', ({ params }) => {
    screenerStore.saved = screenerStore.saved.filter((s) => s.id !== Number(params.id))
    return new HttpResponse(null, { status: 204 })
  }),
]
