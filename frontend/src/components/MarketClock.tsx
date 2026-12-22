import { useEffect, useState } from 'react'

import { useMarketStatus } from '../hooks/overview'
import { formatCountdown } from '../lib/format'

const LABEL = {
  pre: 'Pre-market',
  open: 'Market open',
  post: 'After hours',
  closed: 'Market closed',
}

/** "Market open · closes in 2h 10m" in the top bar. Ticks every 30 seconds. */
export function MarketClock() {
  const { data } = useMarketStatus()
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 30_000)
    return () => clearInterval(id)
  }, [])

  if (!data) return null
  const target = data.is_open ? data.next_close : data.next_open
  const verb = data.is_open ? 'closes' : 'opens'

  return (
    <span
      role="status"
      aria-label="Market status"
      className="hidden items-center gap-2 font-mono text-xs whitespace-nowrap text-muted xl:inline-flex"
    >
      <span
        aria-hidden
        className={`h-1.5 w-1.5 rounded-full ${data.is_open ? 'bg-up' : 'bg-muted'}`}
      />
      {LABEL[data.state]}
      {target && ` · ${verb} in ${formatCountdown(new Date(target), now)}`}
      {data.early_close && data.is_open && ' (early close)'}
    </span>
  )
}
