import { Route, Routes } from 'react-router'

import { SideNav } from './components/SideNav'
import { TopBar } from './components/TopBar'
import { NAV_ITEMS } from './components/navItems'
import { HomePage } from './pages/HomePage'
import { PlaceholderPage } from './pages/PlaceholderPage'

export default function App() {
  return (
    <div className="flex h-full flex-col">
      <TopBar />
      <div className="flex min-h-0 flex-1">
        <SideNav />
        <main className="flex-1 overflow-auto p-6">
          <Routes>
            <Route path="/" element={<HomePage />} />
            {NAV_ITEMS.filter((item) => item.path !== '/').map((item) => (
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
    </div>
  )
}
