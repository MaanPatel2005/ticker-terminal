import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { store } from '../test/tradingStore'
import { PortfolioPage } from './PortfolioPage'

describe('PortfolioPage', () => {
  it('explains an empty account', async () => {
    renderWithProviders(<PortfolioPage />)
    expect(
      await screen.findByRole('heading', { level: 1, name: '$100,000.00' }),
    ).toBeInTheDocument()
    expect(screen.getByText(/No positions yet/)).toBeInTheDocument()
    expect(screen.getByText('No orders yet')).toBeInTheDocument()
  })

  it('shows positions, orders, history, and balances after a trade', async () => {
    await fetch('/api/orders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol: 'AAPL', side: 'buy', quantity: 10, type: 'market' }),
    })
    renderWithProviders(<PortfolioPage />)

    const positions = await screen.findByRole('region', { name: 'Positions' })
    const row = await within(positions).findByRole('row', { name: /AAPL/ })
    expect(row).toHaveTextContent('$2,000.00')
    expect(
      within(screen.getByRole('list', { name: 'Recent orders' })).getByText('filled'),
    ).toBeInTheDocument()
    expect(
      within(screen.getByRole('region', { name: /History/ })).getByText('$97,999.00'),
    ).toBeInTheDocument()
    const balances = screen.getByRole('region', { name: 'Balances' })
    expect(within(balances).getAllByText('$97,999.00').length).toBeGreaterThan(0)
  })

  it('cancels a pending order', async () => {
    store.marketOpen = false
    await fetch('/api/orders', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ symbol: 'MSFT', side: 'buy', quantity: 1, type: 'market' }),
    })
    renderWithProviders(<PortfolioPage />)

    const pending = await screen.findByRole('list', { name: 'Pending orders' })
    expect(pending).toHaveTextContent('waiting')
    await userEvent.click(within(pending).getByRole('button', { name: 'Cancel' }))
    expect(await screen.findByText('cancelled')).toBeInTheDocument()
  })
})

describe('PortfolioPage with a short position', () => {
  it('labels short positions and shows short collateral', async () => {
    store.positions.push({
      symbol: 'TSLA',
      name: 'Tesla, Inc.',
      side: 'short',
      quantity: -10,
      avg_cost: '400',
      cost_basis: '4000',
      price: '380',
      market_value: '-3800.00',
      unrealized_pnl: '200.00',
      unrealized_pnl_percent: '5.00',
      day_change: '20.00',
      day_change_percent: '0.50',
    })
    renderWithProviders(<PortfolioPage />)

    const row = await screen.findByRole('row', { name: /TSLA/ })
    expect(row).toHaveTextContent('short')
    expect(row).toHaveTextContent('-10')
    expect(
      within(screen.getByRole('region', { name: 'Balances' })).getByText('Short collateral'),
    ).toBeInTheDocument()
  })
})
