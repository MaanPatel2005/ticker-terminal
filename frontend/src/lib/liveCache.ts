import type { QueryClient } from '@tanstack/react-query'

import type { Quote } from '../api/market'
import type { LiveMessage } from './live'

const ACCOUNT_KEYS = [['account'], ['portfolio'], ['orders'], ['transactions'], ['performance']]

/** Apply a pushed message to the query cache, so every component updates at once. */
export function applyLiveMessage(client: QueryClient, message: LiveMessage): void {
  if (message.type === 'quote') {
    const quote = message.quote as Quote
    client.setQueryData(['quote', quote.symbol], quote)
    // Lists of quotes (Home, watchlists) keep their order; replace just this one.
    client.setQueriesData<Quote[]>({ queryKey: ['quotes'] }, (list) =>
      list?.map((q) =>
        q.symbol === quote.symbol ? { ...q, ...quote, name: q.name ?? quote.name } : q,
      ),
    )
  } else if (message.type === 'notification') {
    client.invalidateQueries({ queryKey: ['notifications'] })
    client.invalidateQueries({ queryKey: ['alerts'] })
  } else if (message.type === 'account_changed') {
    ACCOUNT_KEYS.forEach((queryKey) => client.invalidateQueries({ queryKey }))
  }
}
