import { useCallback, useContext, useEffect, useSyncExternalStore } from 'react'

import type { LiveStatus } from '../lib/live'
import { LiveContext } from '../lib/liveContext'

/** Keep these symbols' quotes live while the component is on screen. */
export function useLiveSymbols(symbols: string[]): void {
  const connection = useContext(LiveContext)
  const key = [...new Set(symbols)].sort().join(',')
  useEffect(() => {
    if (!connection || !key) return
    const offs = key.split(',').map((s) => connection.subscribe(s))
    return () => offs.forEach((off) => off())
  }, [connection, key])
}

/** "open" when live updates are flowing. */
export function useLiveStatus(): LiveStatus {
  const connection = useContext(LiveContext)
  const subscribe = useCallback(
    (notify: () => void) => (connection ? connection.onStatus(notify) : () => {}),
    [connection],
  )
  return useSyncExternalStore(subscribe, () => connection?.status ?? 'closed')
}
