import { NavLink } from 'react-router'

import { NAV_ITEMS } from './navItems'

export function SideNav() {
  return (
    <nav aria-label="Main" className="w-44 shrink-0 border-r border-border bg-surface py-3">
      <ul>
        {NAV_ITEMS.map((item) => (
          <li key={item.path}>
            <NavLink
              to={item.path}
              end={item.path === '/'}
              className={({ isActive }) =>
                `block border-l-2 px-4 py-2 text-sm transition-colors ${
                  isActive
                    ? 'border-accent bg-surface-2 text-text'
                    : 'border-transparent text-muted hover:bg-surface-2 hover:text-text'
                }`
              }
            >
              {item.label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
