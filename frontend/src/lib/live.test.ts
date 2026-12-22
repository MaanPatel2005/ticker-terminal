import { QueryClient } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import type { Quote } from '../api/market'
import { makeQuote } from '../test/fixtures'
import { LiveConnection, liveUrl, MAX_RETRY_MS, MIN_RETRY_MS } from './live'
import { applyLiveMessage } from './liveCache'

/** A stand-in for the browser WebSocket that tests drive by hand. */
class FakeSocket {
  static OPEN = 1
  static instances: FakeSocket[] = []
  readyState = 0
  sent: unknown[] = []
  onopen: (() => void) | null = null
  onmessage: ((e: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null

  readonly url: string

  constructor(url: string) {
    this.url = url
    FakeSocket.instances.push(this)
  }

  send(data: string) {
    this.sent.push(JSON.parse(data))
  }

  close() {
    this.readyState = 3
    this.onclose?.()
  }

  open() {
    this.readyState = 1
    this.onopen?.()
  }

  receive(message: unknown) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
}

describe('LiveConnection', () => {
  beforeEach(() => {
    FakeSocket.instances = []
    vi.stubGlobal('WebSocket', FakeSocket)
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  const connect = () => {
    const live = new LiveConnection(
      'ws://test/api/ws',
      (u) => new FakeSocket(u) as unknown as WebSocket,
    )
    live.start()
    return live
  }

  it('builds the socket URL from the page location', () => {
    expect(liveUrl({ protocol: 'http:', host: 'localhost:5173' })).toBe(
      'ws://localhost:5173/api/ws',
    )
    expect(liveUrl({ protocol: 'https:', host: 'example.com' })).toBe('wss://example.com/api/ws')
  })

  it('counts subscriptions so shared symbols are requested once', () => {
    const live = connect()
    const socket = FakeSocket.instances[0]
    socket.open()
    const offA = live.subscribe('aapl')
    const offB = live.subscribe('AAPL')
    live.subscribe('MSFT')
    expect(socket.sent.at(-1)).toEqual({ type: 'subscribe', symbols: ['AAPL', 'MSFT'] })
    offA()
    expect(live.symbols).toEqual(['AAPL', 'MSFT']) // still shown elsewhere
    offB()
    expect(socket.sent.at(-1)).toEqual({ type: 'subscribe', symbols: ['MSFT'] })
  })

  it('sends subscriptions made before the socket opened', () => {
    const live = connect()
    live.subscribe('NVDA')
    expect(FakeSocket.instances[0].sent).toEqual([])
    FakeSocket.instances[0].open()
    expect(FakeSocket.instances[0].sent).toEqual([{ type: 'subscribe', symbols: ['NVDA'] }])
    expect(live.status).toBe('open')
  })

  it('reconnects with growing delays, then resets after a success', () => {
    const live = connect()
    const statuses: string[] = []
    live.onStatus((s) => statuses.push(s))
    FakeSocket.instances[0].close()
    expect(statuses).toEqual(['closed'])

    vi.advanceTimersByTime(MIN_RETRY_MS)
    expect(FakeSocket.instances).toHaveLength(2)
    FakeSocket.instances[1].close()
    vi.advanceTimersByTime(MIN_RETRY_MS) // the second wait is twice as long
    expect(FakeSocket.instances).toHaveLength(2)
    vi.advanceTimersByTime(MIN_RETRY_MS)
    expect(FakeSocket.instances).toHaveLength(3)

    for (let i = 0; i < 10; i++) {
      FakeSocket.instances.at(-1)!.close()
      vi.advanceTimersByTime(MAX_RETRY_MS)
    }
    FakeSocket.instances.at(-1)!.open()
    expect(live.status).toBe('open')
    live.stop()
    expect(live.status).toBe('closed')
  })

  it('passes messages to listeners and ignores malformed ones', () => {
    const live = connect()
    const got: unknown[] = []
    live.onMessage((m) => got.push(m))
    FakeSocket.instances[0].open()
    FakeSocket.instances[0].receive({ type: 'account_changed' })
    FakeSocket.instances[0].onmessage?.({ data: 'not json' })
    expect(got).toEqual([{ type: 'account_changed' }])
  })
})

describe('applyLiveMessage', () => {
  it('updates a quote and the same quote inside lists', () => {
    const client = new QueryClient()
    client.setQueryData(['quote', 'AAPL'], makeQuote('AAPL', { price: 100 }))
    client.setQueryData(
      ['quotes', 'AAPL,MSFT'],
      [makeQuote('AAPL', { price: 100 }), makeQuote('MSFT')],
    )

    applyLiveMessage(client, {
      type: 'quote',
      quote: makeQuote('AAPL', { price: 105, name: null }),
    })

    expect(client.getQueryData<Quote>(['quote', 'AAPL'])?.price).toBe(105)
    const list = client.getQueryData<Quote[]>(['quotes', 'AAPL,MSFT'])!
    expect(list.map((q) => q.price)).toEqual([105, 200])
    expect(list[0].name).toBe('Apple Inc.') // keeps the name the list already had
  })

  it('refreshes notifications and account data on events', () => {
    const client = new QueryClient()
    const spy = vi.spyOn(client, 'invalidateQueries')
    applyLiveMessage(client, { type: 'notification' })
    applyLiveMessage(client, { type: 'account_changed' })
    const keys = spy.mock.calls.map((c) => (c[0] as { queryKey: string[] }).queryKey[0])
    expect(keys).toEqual([
      'notifications',
      'alerts',
      'account',
      'portfolio',
      'orders',
      'transactions',
      'performance',
    ])
  })
})
