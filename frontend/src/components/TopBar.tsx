import { Link, NavLink } from 'react-router'

import { BackendStatus } from './BackendStatus'
import { NAV_ITEMS, SETTINGS_ITEM } from './navItems'
import { ThemeToggle } from './ThemeToggle'

export function TopBar() {
  return (
    <header className="sticky top-0 z-10 border-b border-border bg-canvas/90 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-6 px-6">
        <Link to="/" className="flex shrink-0 items-center gap-2" aria-label="Ticker Terminal home">
          <img src="/favicon.svg" alt="" className="h-7 w-7" />
          <span className="text-lg font-bold tracking-tight">
            Ticker<span className="text-accent">Terminal</span>
          </span>
        </Link>

        <div className="relative w-full max-w-xs">
          <svg
            aria-hidden
            viewBox="0 0 24 24"
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <circle cx="11" cy="11" r="7" />
            <path d="m20 20-3.5-3.5" />
          </svg>
          <input
            type="search"
            disabled
            placeholder="Search (Phase 1)"
            aria-label="Search tickers"
            className="h-10 w-full rounded-full border border-border bg-surface pr-4 pl-9 text-sm placeholder:text-muted disabled:cursor-not-allowed"
          />
        </div>

        <nav aria-label="Main" className="ml-auto flex items-center overflow-x-auto">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `rounded-full px-2.5 py-2 text-sm font-medium whitespace-nowrap transition-colors ${
                  isActive ? 'text-accent' : 'text-text hover:bg-surface-hover'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-2">
          <BackendStatus />
          <ThemeToggle />
          <NavLink
            to={SETTINGS_ITEM.path}
            aria-label={SETTINGS_ITEM.label}
            title={SETTINGS_ITEM.label}
            className={({ isActive }) =>
              `grid h-9 w-9 place-items-center rounded-full transition-colors hover:bg-surface-hover ${
                isActive ? 'text-accent' : 'text-muted hover:text-text'
              }`
            }
          >
            <svg
              viewBox="0 0 24 24"
              className="h-5 w-5"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
            >
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z" />
            </svg>
          </NavLink>
        </div>
      </div>
    </header>
  )
}
