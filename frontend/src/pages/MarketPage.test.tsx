import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { MarketPage } from './MarketPage'

describe('MarketPage', () => {
  it('shows index cards with a chart link for tradable indices', async () => {
    renderWithProviders(<MarketPage />)

    const indices = await screen.findByRole('region', { name: 'Indices' })
    expect(await within(indices).findByText('7,349.16')).toBeInTheDocument()
    expect(within(indices).getByText('+0.66% today')).toBeInTheDocument()
    expect(within(indices).getByRole('link', { name: 'Chart via SPY' })).toHaveAttribute(
      'href',
      '/stocks/SPY',
    )
    expect(within(indices).getByRole('button', { name: 'What is VIX?' })).toBeInTheDocument()
  })

  it('shows breadth and switches movers lists', async () => {
    renderWithProviders(<MarketPage />)
    const movers = await screen.findByRole('region', { name: /S&P 500 movers/ })

    expect(await within(movers).findByText('305 advancing')).toBeInTheDocument()
    expect(within(movers).getByRole('link', { name: /CSGP/ })).toHaveTextContent('+8.77%')

    await userEvent.click(within(movers).getByRole('button', { name: 'Most active' }))
    expect(within(movers).getByRole('link', { name: /NVDA/ })).toHaveTextContent('210M')
    expect(within(movers).getByText(/Session of Dec 21, 2026/)).toBeInTheDocument()
  })

  it('ranks sectors for the chosen period and skips missing values', async () => {
    renderWithProviders(<MarketPage />)
    const sectors = await screen.findByRole('region', { name: /Sectors/ })
    await within(sectors).findByText('Technology')

    let rows = within(sectors).getAllByRole('link')
    expect(rows.map((r) => r.textContent)).toEqual([
      expect.stringContaining('Technology'),
      expect.stringContaining('Energy'),
      expect.stringContaining('Financials'),
    ])

    await userEvent.click(within(sectors).getByRole('button', { name: 'YTD' }))
    rows = within(sectors).getAllByRole('link')
    expect(rows).toHaveLength(2) // Energy has no YTD value
  })

  it('draws the heat map grouped by sector', async () => {
    renderWithProviders(<MarketPage />)
    const heat = await screen.findByRole('region', { name: /heat map/ })
    const tech = await within(heat).findByRole('region', { name: 'Information Technology' })
    const tiles = within(tech).getAllByRole('link')
    expect(tiles.map((t) => t.textContent)).toEqual(['MSFT+4.50%', 'AAPL+1.26%', 'NVDA0.00%'])
  })
})
