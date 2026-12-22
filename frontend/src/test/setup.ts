import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterAll, afterEach, beforeAll, vi } from 'vitest'

import { charts, createFakeChart } from './chartMock'
import { server } from './server'
import { resetAlertsStore } from './alertsStore'
import { resetScreenerStore } from './screenerStore'
import { resetTradingStore } from './tradingStore'

vi.mock('lightweight-charts', async (importOriginal) => ({
  ...(await importOriginal<typeof import('lightweight-charts')>()),
  createChart: createFakeChart,
}))

beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
afterEach(() => {
  server.resetHandlers()
  cleanup()
  charts.length = 0
  localStorage.clear()
  resetTradingStore()
  resetScreenerStore()
  resetAlertsStore()
})
afterAll(() => server.close())
