import { BackendStatus } from './BackendStatus'

export function TopBar() {
  return (
    <header className="flex h-12 shrink-0 items-center gap-4 border-b border-border bg-surface px-4">
      <div className="flex items-center gap-2">
        <img src="/favicon.svg" alt="" className="h-6 w-6" />
        <span className="font-semibold tracking-wide">
          Ticker<span className="text-accent">Terminal</span>
        </span>
      </div>
      <input
        type="search"
        disabled
        placeholder="Search tickers (coming in Phase 1)"
        aria-label="Search tickers"
        className="ml-4 w-80 rounded border border-border bg-surface-2 px-3 py-1 text-sm placeholder:text-muted disabled:cursor-not-allowed"
      />
      <div className="ml-auto">
        <BackendStatus />
      </div>
    </header>
  )
}
