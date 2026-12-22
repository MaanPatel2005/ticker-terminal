/**
 * One WebSocket per browser tab for live updates (see backend app/api/live.py).
 *
 * - Components subscribe to the symbols they show; subscriptions are counted,
 *   so a symbol shown twice is requested once and dropped when the last view goes.
 * - The server pushes quotes for those symbols and app-wide events
 *   (notification, account_changed).
 * - If the socket drops it reconnects with growing delays (1 s up to 30 s) and
 *   re-sends the subscriptions. Pages keep their regular polling meanwhile.
 */

export type LiveStatus = 'connecting' | 'open' | 'closed'

export interface LiveMessage {
  type: string
  [key: string]: unknown
}

type Listener = (message: LiveMessage) => void

export const MIN_RETRY_MS = 1000
export const MAX_RETRY_MS = 30_000

export function liveUrl(location: Pick<Location, 'protocol' | 'host'> = window.location): string {
  const scheme = location.protocol === 'https:' ? 'wss:' : 'ws:'
  return scheme + '//' + location.host + '/api/ws'
}

export class LiveConnection {
  private socket: WebSocket | null = null
  private counts = new Map<string, number>()
  private listeners = new Set<Listener>()
  private statusListeners = new Set<(status: LiveStatus) => void>()
  private retryMs = MIN_RETRY_MS
  private retryTimer: ReturnType<typeof setTimeout> | null = null
  private stopped = false
  status: LiveStatus = 'closed'

  private readonly url: string
  private readonly makeSocket: (url: string) => WebSocket

  constructor(url: string, makeSocket: (url: string) => WebSocket = (u) => new WebSocket(u)) {
    this.url = url
    this.makeSocket = makeSocket
  }

  start(): void {
    this.stopped = false
    this.connect()
  }

  stop(): void {
    this.stopped = true
    if (this.retryTimer) clearTimeout(this.retryTimer)
    this.socket?.close()
    this.socket = null
    this.setStatus('closed')
  }

  /** Watch a symbol. Returns a function that stops watching it. */
  subscribe(symbol: string): () => void {
    const key = symbol.toUpperCase()
    this.counts.set(key, (this.counts.get(key) ?? 0) + 1)
    if (this.counts.get(key) === 1) this.sendSubscriptions()
    return () => {
      const count = (this.counts.get(key) ?? 1) - 1
      if (count <= 0) {
        this.counts.delete(key)
        this.sendSubscriptions()
      } else {
        this.counts.set(key, count)
      }
    }
  }

  get symbols(): string[] {
    return [...this.counts.keys()].sort()
  }

  onMessage(listener: Listener): () => void {
    this.listeners.add(listener)
    return () => this.listeners.delete(listener)
  }

  onStatus(listener: (status: LiveStatus) => void): () => void {
    this.statusListeners.add(listener)
    return () => this.statusListeners.delete(listener)
  }

  private setStatus(status: LiveStatus) {
    this.status = status
    this.statusListeners.forEach((l) => l(status))
  }

  private connect() {
    if (this.stopped) return
    this.setStatus('connecting')
    let socket: WebSocket
    try {
      socket = this.makeSocket(this.url)
    } catch {
      this.scheduleRetry()
      return
    }
    this.socket = socket
    socket.onopen = () => {
      this.retryMs = MIN_RETRY_MS
      this.setStatus('open')
      this.sendSubscriptions()
    }
    socket.onmessage = (event) => {
      let message: LiveMessage
      try {
        message = JSON.parse(String(event.data)) as LiveMessage
      } catch {
        return
      }
      this.listeners.forEach((l) => l(message))
    }
    socket.onclose = () => {
      if (this.socket === socket) this.socket = null
      this.setStatus('closed')
      this.scheduleRetry()
    }
    socket.onerror = () => socket.close()
  }

  private scheduleRetry() {
    if (this.stopped) return
    const delay = this.retryMs
    this.retryMs = Math.min(this.retryMs * 2, MAX_RETRY_MS)
    this.retryTimer = setTimeout(() => this.connect(), delay)
  }

  private sendSubscriptions() {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ type: 'subscribe', symbols: this.symbols }))
    }
  }
}
