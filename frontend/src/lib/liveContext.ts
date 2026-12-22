import { createContext } from 'react'

import type { LiveConnection } from './live'

/** The tab's live connection, provided by <LiveProvider>. */
export const LiveContext = createContext<LiveConnection | null>(null)
