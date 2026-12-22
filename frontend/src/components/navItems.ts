export interface NavItem {
  path: string
  label: string
  /** Roadmap phase that builds this page (see PLAN.md). */
  phase: number
}

export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Home', phase: 1 },
  { path: '/market', label: 'Market', phase: 3 },
  { path: '/economy', label: 'Economy', phase: 3 },
  { path: '/portfolio', label: 'Portfolio', phase: 4 },
  { path: '/watchlists', label: 'Watchlists', phase: 4 },
  { path: '/screener', label: 'Screener', phase: 5 },
  { path: '/alerts', label: 'Alerts', phase: 6 },
  { path: '/forecast', label: 'Forecast', phase: 8 },
]

/** Shown as a gear icon in the top bar rather than a text link. */
export const SETTINGS_ITEM: NavItem = { path: '/settings', label: 'Settings', phase: 4 }
