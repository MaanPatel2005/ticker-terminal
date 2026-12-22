import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import App from './App'
import { renderWithProviders } from './test/render'

describe('App shell', () => {
  it('shows the brand and every nav item in the top bar', () => {
    renderWithProviders(<App />)

    expect(screen.getByRole('link', { name: 'Ticker Terminal home' })).toBeInTheDocument()
    const nav = screen.getByRole('navigation', { name: 'Main' })
    for (const label of ['Home', 'Market', 'Economy', 'Portfolio', 'Screener', 'Alerts']) {
      expect(within(nav).getByRole('link', { name: label })).toBeInTheDocument()
    }
  })

  it('shows the paper account value on the home page', () => {
    renderWithProviders(<App />)

    expect(screen.getByRole('heading', { level: 1, name: '$100,000.00' })).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Chart range' })).toBeInTheDocument()
  })

  it('navigates to a placeholder page when a nav link is clicked', async () => {
    renderWithProviders(<App />)

    await userEvent.click(screen.getByRole('link', { name: 'Screener' }))

    expect(screen.getByRole('heading', { name: 'Screener' })).toBeInTheDocument()
    expect(screen.getByText(/Coming in Phase 5/)).toBeInTheDocument()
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
})
