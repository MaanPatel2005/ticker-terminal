import { Route, Routes } from 'react-router'

import { NAV_ITEMS, SETTINGS_ITEM } from './components/navItems'
import { OfflineBanner } from './components/OfflineBanner'
import { TopBar } from './components/TopBar'
import { EconomyPage } from './pages/EconomyPage'
import { HomePage } from './pages/HomePage'
import { MarketPage } from './pages/MarketPage'
import { PlaceholderPage } from './pages/PlaceholderPage'
import { SecurityPage } from './pages/SecurityPage'

/** Pages that exist; the rest of the nav shows a placeholder. */
const BUILT = new Set(['/', '/market', '/economy'])

export default function App() {
  return (
    <div className="min-h-full">
      <TopBar />
      <OfflineBanner />
      <main className="mx-auto max-w-[1440px] px-8 pt-10 pb-16">
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/stocks/:symbol" element={<SecurityPage />} />
          <Route path="/market" element={<MarketPage />} />
          <Route path="/economy" element={<EconomyPage />} />
          {[...NAV_ITEMS.filter((item) => !BUILT.has(item.path)), SETTINGS_ITEM].map((item) => (
            <Route
              key={item.path}
              path={item.path}
              element={<PlaceholderPage title={item.label} phase={item.phase} />}
            />
          ))}
          <Route path="*" element={<PlaceholderPage title="Page not found" phase={0} />} />
        </Routes>
      </main>
      <footer className="mx-auto max-w-[1440px] border-t border-hairline px-8 py-6 text-xs text-muted">
        Educational project, not financial advice. Prices are free, delayed data from Yahoo Finance.
        Economic data from FRED. Charts by{' '}
        <a
          href="https://www.tradingview.com/lightweight-charts/"
          target="_blank"
          rel="noreferrer"
          className="underline decoration-hairline-strong underline-offset-2 hover:text-text"
        >
          TradingView Lightweight Charts
        </a>
      </footer>
    </div>
  )
}
