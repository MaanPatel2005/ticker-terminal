import { useLiveStatus } from '../hooks/live'
import { useHealth } from '../hooks/useHealth'

/** Quiet dot: green when the API answers, red when it does not. */
export function BackendStatus() {
  const { data, isPending, isError } = useHealth()
  const live = useLiveStatus()

  let dot = 'bg-muted'
  let label = 'Connecting to API'
  if (isError) {
    dot = 'bg-down'
    label = 'Backend offline'
  } else if (!isPending && data.status === 'ok') {
    dot = 'bg-up'
    label = `API connected (v${data.version})` + (live === 'open' ? ' · live updates on' : '')
  }

  return (
    <span role="status" title={label} className="grid h-9 w-6 place-items-center">
      <span aria-hidden className={`h-1.5 w-1.5 rounded-full ${dot}`} />
      <span className="sr-only">{label}</span>
    </span>
  )
}
