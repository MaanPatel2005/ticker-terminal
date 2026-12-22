import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import App from './App'
import { renderWithProviders } from './test/render'
import { server } from './test/server'

describe('App shell', () => {
  it('shows the logo, search and every nav item', () => {
    renderWithProviders(<App />)

    expect(screen.getByRole('link', { name: 'Ticker Terminal home' })).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Search stocks and ETFs' })).toBeInTheDocument()
    const nav = screen.getByRole('navigation', { name: 'Main' })
    for (const label of ['Home', 'Market', 'Economy', 'Portfolio', 'Screener', 'Alerts']) {
      expect(within(nav).getByRole('link', { name: label })).toBeInTheDocument()
    }
  })

  it('opens the market snapshot at home', async () => {
    renderWithProviders(<App />)
    expect(await screen.findByText(/S&P 500 · SPY/)).toBeInTheDocument()
  })

  it('opens a stock page by URL', async () => {
    renderWithProviders(<App />, { route: '/stocks/AAPL' })
    expect(await screen.findByRole('heading', { name: 'Apple Inc. · AAPL' })).toBeInTheDocument()
  })

  it('navigates to a planned page', async () => {
    renderWithProviders(<App />)
    await userEvent.click(screen.getByRole('link', { name: 'Screener' }))

    expect(screen.getByRole('heading', { name: 'Screener' })).toBeInTheDocument()
    expect(screen.getByText('Planned for Phase 5')).toBeInTheDocument()
  })

  it('opens settings from the gear icon', async () => {
    renderWithProviders(<App />)
    await userEvent.click(screen.getByRole('link', { name: 'Settings' }))
    expect(screen.getByRole('heading', { name: 'Settings' })).toBeInTheDocument()
  })

  it('shows a not-found page for unknown routes', () => {
    renderWithProviders(<App />, { route: '/nope' })
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })

  it('shows how to start the backend when it is offline', async () => {
    server.use(http.get('/api/health', () => new HttpResponse(null, { status: 500 })))
    renderWithProviders(<App />, { route: '/nope' })

    expect(await screen.findByRole('alert')).toHaveTextContent('uvicorn app.main:app --reload')
  })
})
