import { useHealth } from '../hooks/useHealth'

/** Shown under the top bar only while the backend cannot be reached. */
export function OfflineBanner() {
  const { isError } = useHealth()
  if (!isError) return null
  return (
    <div role="alert" className="border-b border-hairline bg-raised">
      <p className="mx-auto max-w-[1440px] px-8 py-2 text-sm text-secondary">
        Can’t reach the Ticker Terminal API. Start it with{' '}
        <code className="rounded border border-hairline-strong px-1.5 font-mono text-xs">
          uvicorn app.main:app --reload
        </code>{' '}
        in the backend folder
      </p>
    </div>
  )
}
