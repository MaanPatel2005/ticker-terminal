import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import App from './App'
import { renderWithProviders } from './test/render'

describe('App shell', () => {
  it('shows the brand and every nav item', () => {
    renderWithProviders(<App />)

    expect(screen.getByText('Terminal')).toBeInTheDocument()
    const nav = screen.getByRole('navigation', { name: 'Main' })
    for (const label of ['Home', 'Market', 'Economy', 'Portfolio', 'Screener', 'Alerts']) {
      expect(nav).toHaveTextContent(label)
    }
  })

  it('navigates to a placeholder page when a nav link is clicked', async () => {
    renderWithProviders(<App />)

    await userEvent.click(screen.getByRole('link', { name: 'Screener' }))

    expect(screen.getByRole('heading', { name: 'Screener' })).toBeInTheDocument()
    expect(screen.getByText(/Coming in Phase 5/)).toBeInTheDocument()
  })

  it('shows a not-found page for unknown routes', () => {
    renderWithProviders(<App />, { route: '/nope' })

    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  })
})
