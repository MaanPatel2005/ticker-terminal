import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'

/** Default fake backend responses used by every test (override per test with server.use). */
export const handlers = [
  http.get('/api/health', () =>
    HttpResponse.json({
      status: 'ok',
      version: '0.0.1',
      environment: 'test',
      time: '2026-01-01T00:00:00Z',
    }),
  ),
]

export const server = setupServer(...handlers)
