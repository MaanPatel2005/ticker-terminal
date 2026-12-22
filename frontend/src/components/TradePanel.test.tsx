import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { STATUS } from '../test/overviewFixtures'
import { store } from '../test/tradingStore'
import { TradePanel } from './TradePanel'

describe('TradePanel', () => {
  it('estimates, confirms, and places a buy', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    expect(await screen.findByText('$100,000.00 buying power')).toBeInTheDocument()

    const review = screen.getByRole('button', { name: 'Review order' })
    expect(review).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Shares'), '5')
    expect(await screen.findByText('$1,001.00')).toBeInTheDocument() // 5 x $200 + $1

    await userEvent.click(review)
    const dialog = screen.getByRole('dialog', { name: 'Buy 5 AAPL?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Buy' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Bought 5 AAPL at $200.00')
    expect(store.orders).toHaveLength(1)
  })

  it('ignores letters in the share count', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    await userEvent.type(screen.getByLabelText('Shares'), '1a2')
    expect(screen.getByLabelText('Shares')).toHaveValue('12')
  })

  it('shows why an order was rejected', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Sell' }))
    expect(await screen.findByText('0 shares owned')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Shares'), '3')
    await userEvent.click(screen.getByRole('button', { name: 'Review order' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Sell' }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      'You can sell at most 0 shares of AAPL.',
    )
  })

  it('explains queued orders while the market is closed', async () => {
    server.use(
      http.get('/api/market/status', () =>
        HttpResponse.json({ ...STATUS, state: 'closed', is_open: false }),
      ),
    )
    store.marketOpen = false
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    expect(
      await screen.findByText(/Orders wait and can fill from the next open/),
    ).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Shares'), '2')
    await userEvent.click(screen.getByRole('button', { name: 'Review order' }))
    expect(screen.getByRole('dialog')).toHaveTextContent('can fill from the next open')
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Buy' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Order placed: buy 2 AAPL (market)')
  })

  it('cancel closes the review without ordering', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    await userEvent.type(await screen.findByLabelText('Shares'), '1')
    await userEvent.click(screen.getByRole('button', { name: 'Review order' }))
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(store.orders).toHaveLength(0)
  })
})

describe('TradePanel order types', () => {
  it('sends a limit order with its price and time in force', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Limit' }))
    await userEvent.type(screen.getByLabelText('Limit price'), '190.50')
    await userEvent.type(screen.getByLabelText('Shares'), '3')
    await userEvent.click(screen.getByRole('button', { name: 'Until cancelled' }))
    expect(
      screen.getByText('Fills only at $190.50 or lower. Active until you cancel it'),
    ).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Review order' }))
    await userEvent.click(within(screen.getByRole('dialog')).getByRole('button', { name: 'Buy' }))

    expect(await screen.findByRole('status')).toHaveTextContent('Order placed: buy 3 AAPL (limit)')
    expect(store.lastOrderRequest).toEqual({
      symbol: 'AAPL',
      side: 'buy',
      quantity: 3,
      type: 'limit',
      limit_price: '190.50',
      time_in_force: 'gtc',
    })
  })

  it('needs a price before a stop order can be reviewed', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Stop' }))
    await userEvent.type(screen.getByLabelText('Shares'), '1')
    expect(screen.getByRole('button', { name: 'Review order' })).toBeDisabled()
    await userEvent.type(screen.getByLabelText('Stop price'), '180')
    expect(screen.getByRole('button', { name: 'Review order' })).toBeEnabled()
  })

  it('explains short collateral before shorting', async () => {
    renderWithProviders(<TradePanel symbol="AAPL" price={200} />)
    await userEvent.click(await screen.findByRole('button', { name: 'Short' }))
    expect(screen.getByRole('button', { name: 'What is Short selling?' })).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Shares'), '2')
    expect(screen.getByText('$399.00')).toBeInTheDocument() // proceeds: 2 x $200 - $1
    await userEvent.click(screen.getByRole('button', { name: 'Review order' }))
    expect(screen.getByRole('dialog', { name: 'Short 2 AAPL?' })).toHaveTextContent('150%')
  })
})
