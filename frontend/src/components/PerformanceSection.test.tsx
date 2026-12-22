import { render, screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { charts } from '../test/chartMock'
import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { store } from '../test/tradingStore'
import { PerformanceChart } from './PerformanceChart'
import { PerformanceSection } from './PerformanceSection'

describe('PerformanceSection', () => {
  it('compares the account with SPY', async () => {
    renderWithProviders(<PerformanceSection />)

    expect(await screen.findByText('+2.50%')).toBeInTheDocument()
    expect(screen.getByText('+1.25%')).toBeInTheDocument()
    expect(screen.getByText('You are ahead of SPY by 1.25 pts')).toBeInTheDocument()
    expect(screen.getByText(/Since Jun 10, 2026/)).toBeInTheDocument()
    expect(screen.getByTestId('performance-chart')).toBeInTheDocument()
  })

  it('explains the chart before there is a second day', async () => {
    store.performance = {
      ...store.performance,
      points: [store.performance.points[0]],
      account_return: '-0.50',
      benchmark_return: '0.10',
    }
    renderWithProviders(<PerformanceSection />)

    expect(await screen.findByText(/The chart fills in as days pass/)).toBeInTheDocument()
    expect(screen.getByText('You are behind SPY by 0.60 pts')).toBeInTheDocument()
    expect(screen.queryByTestId('performance-chart')).not.toBeInTheDocument()
  })

  it('handles a missing benchmark and errors', async () => {
    store.performance = { ...store.performance, benchmark_return: null }
    const { unmount } = renderWithProviders(<PerformanceSection />)
    expect(await screen.findByText('—')).toBeInTheDocument()
    expect(screen.queryByText(/You are/)).not.toBeInTheDocument()
    unmount()

    server.use(http.get('/api/performance', () => new HttpResponse(null, { status: 500 })))
    renderWithProviders(<PerformanceSection />)
    expect(
      await screen.findByText('Performance is unavailable right now', {}, { timeout: 4000 }),
    ).toBeInTheDocument()
  })
})

describe('PerformanceChart', () => {
  it('draws the account and SPY, skipping days without a SPY value', () => {
    render(<PerformanceChart points={store.performance.points} />)
    const [spy, account] = charts[0].series
    expect(spy.data).toHaveLength(2) // the last point has no benchmark value
    expect(account.data).toEqual([
      { time: '2026-06-10', value: 0 },
      { time: '2026-06-12', value: 2 },
      { time: '2026-06-15', value: 2.5 },
    ])
    expect(account.priceLines).toEqual([expect.objectContaining({ price: 0 })])
  })

  it('draws nothing with fewer than two points', () => {
    render(<PerformanceChart points={store.performance.points.slice(0, 1)} />)
    expect(charts).toHaveLength(0)
  })
})
