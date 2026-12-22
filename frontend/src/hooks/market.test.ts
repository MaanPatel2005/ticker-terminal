import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { makeQuote } from '../test/fixtures'
import { server } from '../test/server'
import { fetchQuotesBatched, MAX_BATCH } from './market'

describe('fetchQuotesBatched', () => {
  it('splits big lists into batches of 25 and keeps the original order', async () => {
    // Regression: a 26-symbol watchlist sent one request the API rejects.
    const batches: string[][] = []
    server.use(
      http.get('/api/quotes', ({ request }) => {
        const symbols = (new URL(request.url).searchParams.get('symbols') ?? '').split(',')
        batches.push(symbols)
        if (symbols.length > MAX_BATCH) return new HttpResponse(null, { status: 422 })
        return HttpResponse.json(symbols.map((s) => makeQuote(s)))
      }),
    )
    const symbols = Array.from(
      { length: 26 },
      (_, i) => 'S' + String.fromCharCode(65 + (i % 26)) + i,
    )

    const quotes = await fetchQuotesBatched(symbols)

    expect(batches.map((b) => b.length)).toEqual([25, 1])
    expect(quotes.map((q) => q.symbol)).toEqual(symbols)
  })
})
