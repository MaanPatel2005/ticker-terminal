import { useHealth } from '../hooks/useHealth'

/** Small dot showing whether the backend API is reachable. */
export function BackendStatus() {
  const { data, isPending, isError } = useHealth()

  let dot = 'bg-muted'
  let label = 'Connecting…'
  if (isError) {
    dot = 'bg-down'
    label = 'Backend offline'
  } else if (!isPending && data.status === 'ok') {
    dot = 'bg-up'
    label = `API v${data.version}`
  }

  return (
    <div role="status" title={label} className="flex items-center gap-2 text-xs text-muted">
      <span aria-hidden className={`h-2 w-2 rounded-full ${dot}`} />
      <span className="sr-only xl:not-sr-only">{label}</span>
    </div>
  )
}
