import { Route, Routes } from 'react-router'

import { NAV_ITEMS, SETTINGS_ITEM } from './components/navItems'
import { TopBar } from './components/TopBar'
import { HomePage } from './pages/HomePage'
import { PlaceholderPage } from './pages/PlaceholderPage'

export default function App() {
  return (
    <div className="min-h-full">
      <TopBar />
      <main className="mx-auto max-w-7xl px-6 py-10">
        <Routes>
          <Route path="/" element={<HomePage />} />
          {[...NAV_ITEMS.filter((item) => item.path !== '/'), SETTINGS_ITEM].map((item) => (
            <Route
              key={item.path}
              path={item.path}
              element={<PlaceholderPage title={item.label} phase={item.phase} />}
            />
          ))}
          <Route path="*" element={<PlaceholderPage title="Page not found" phase={0} />} />
        </Routes>
      </main>
    </div>
  )
}
