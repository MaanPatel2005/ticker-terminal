import { Settings } from 'lucide-react'
import { NavLink } from 'react-router'

import { BackendStatus } from './BackendStatus'
import { Logo } from './Logo'
import { MarketClock } from './MarketClock'
import { NotificationBell } from './NotificationBell'
import { NAV_ITEMS, SETTINGS_ITEM } from './navItems'
import { ThemeToggle } from './ThemeToggle'
import { TickerSearch } from './TickerSearch'

export function TopBar() {
  return (
    <header className="sticky top-0 z-20 border-b border-hairline bg-page/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-8 px-8">
        <Logo />
        <TickerSearch />

        <nav aria-label="Main" className="ml-auto flex h-full items-stretch gap-6">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `-mb-px flex items-center border-b-2 text-sm whitespace-nowrap transition-colors duration-150 ease-soft ${
                  isActive
                    ? 'border-accent text-text'
                    : 'border-transparent text-secondary hover:text-text'
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="flex shrink-0 items-center gap-1">
          <MarketClock />
          <BackendStatus />
          <NotificationBell />
          <ThemeToggle />
          <NavLink
            to={SETTINGS_ITEM.path}
            aria-label={SETTINGS_ITEM.label}
            title={SETTINGS_ITEM.label}
            className={({ isActive }) =>
              `grid h-9 w-9 place-items-center rounded-lg transition-colors duration-150 ease-soft hover:bg-raised ${
                isActive ? 'text-accent' : 'text-muted hover:text-text'
              }`
            }
          >
            <Settings size={18} strokeWidth={1.5} aria-hidden />
          </NavLink>
        </div>
      </div>
    </header>
  )
}
