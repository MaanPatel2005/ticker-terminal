import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'

import { makeHistory, makeNews, makeProfile, makeQuote, makeStatement, SYMBOLS } from './fixtures'
import { CURVES, ECON, INDICES, SECTORS, SNAPSHOT, STATUS } from './overviewFixtures'
import { alertsHandlers } from './alertsStore'
import { forecastHandlers } from './forecastFixtures'
import { screenerHandlers } from './screenerStore'
import { tradingHandlers } from './tradingStore'

/** Default fake backend used by every test (override per test with server.use). */
export const handlers = [
  http.get('/api/health', () =>
    HttpResponse.json({
      status: 'ok',
      version: '0.1.0',
      environment: 'test',
      time: '2026-01-01T00:00:00Z',
    }),
  ),
  http.get('/api/search', ({ request }) => {
    const q = (new URL(request.url).searchParams.get('q') ?? '').toLowerCase()
    return HttpResponse.json(
      SYMBOLS.filter(
        (s) => s.symbol.toLowerCase().startsWith(q) || s.name.toLowerCase().includes(q),
      ),
    )
  }),
  http.get('/api/quotes/:symbol', ({ params }) => {
    const symbol = String(params.symbol)
    if (symbol === 'ZZZZ') return HttpResponse.json({ detail: 'Unknown symbol' }, { status: 404 })
    return HttpResponse.json(makeQuote(symbol))
  }),
  http.get('/api/quotes', ({ request }) => {
    const symbols = (new URL(request.url).searchParams.get('symbols') ?? '').split(',')
    return HttpResponse.json(
      symbols.map((s, i) => makeQuote(s, { change_percent: i % 2 ? -0.5 * i : 0.4 * i })),
    )
  }),
  http.get('/api/history/:symbol', ({ params, request }) => {
    const range = new URL(request.url).searchParams.get('range') ?? '1D'
    return HttpResponse.json(makeHistory(String(params.symbol), range))
  }),
]

handlers.push(
  http.get('/api/company/:symbol/profile', ({ params }) =>
    HttpResponse.json(makeProfile(String(params.symbol))),
  ),
  http.get('/api/company/:symbol/financials', ({ params, request }) => {
    const symbol = String(params.symbol)
    if (symbol === 'SPY') {
      return HttpResponse.json({ detail: 'SPY is an ETF' }, { status: 404 })
    }
    const url = new URL(request.url)
    return HttpResponse.json(
      makeStatement(
        symbol,
        (url.searchParams.get('statement') ?? 'income') as 'income',
        (url.searchParams.get('period') ?? 'annual') as 'annual',
      ),
    )
  }),
  http.get('/api/news', ({ request }) => {
    const symbol = new URL(request.url).searchParams.get('symbol')
    return HttpResponse.json(makeNews(symbol ?? 'Market'))
  }),
)

handlers.push(
  http.get('/api/market/status', () => HttpResponse.json(STATUS)),
  http.get('/api/market/indices', () => HttpResponse.json(INDICES)),
  http.get('/api/market/sectors', () => HttpResponse.json(SECTORS)),
  http.get('/api/market/snapshot', () => HttpResponse.json(SNAPSHOT)),
  http.get('/api/econ/overview', () => HttpResponse.json(ECON)),
  http.get('/api/econ/series/:key', ({ params }) =>
    HttpResponse.json(ECON.find((s) => s.id === params.key) ?? ECON[0]),
  ),
  http.get('/api/econ/yield-curve', () => HttpResponse.json(CURVES)),
)

handlers.push(...tradingHandlers, ...screenerHandlers, ...alertsHandlers, ...forecastHandlers)

export const server = setupServer(...handlers)
