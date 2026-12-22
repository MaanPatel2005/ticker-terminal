import { formatStamp } from '../lib/format'
import { HelpTip } from './HelpTip'

interface Props {
  asOf: string
  stale?: boolean
}

/** The signature time stamp on every live figure: "3:55 PM ET · delayed". */
export function Stamp({ asOf, stale = false }: Props) {
  const time = formatStamp(new Date(asOf))
  return (
    <span className="inline-flex items-center gap-1 font-mono text-xs text-muted">
      {stale ? (
        <span className="text-warn">Last updated {time} · source unavailable</span>
      ) : (
        <span>{time} · delayed</span>
      )}
      <HelpTip term="delayed_data" />
    </span>
  )
}
