import { useQueryClient } from '@tanstack/react-query'
import { type ReactNode, useEffect } from 'react'

import type { LiveConnection } from '../lib/live'
import { applyLiveMessage } from '../lib/liveCache'
import { LiveContext } from '../lib/liveContext'

/** Provides one live connection to the app and routes its messages into the cache. */
export function LiveProvider({
  connection,
  children,
}: {
  connection: LiveConnection
  children: ReactNode
}) {
  const client = useQueryClient()

  useEffect(() => {
    const off = connection.onMessage((message) => applyLiveMessage(client, message))
    connection.start()
    return () => {
      off()
      connection.stop()
    }
  }, [connection, client])

  return <LiveContext.Provider value={connection}>{children}</LiveContext.Provider>
}
