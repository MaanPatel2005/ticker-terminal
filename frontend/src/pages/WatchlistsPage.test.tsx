import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { store } from '../test/tradingStore'
import { WatchlistsPage } from './WatchlistsPage'

describe('WatchlistsPage', () => {
  it('shows the first list with quotes and removes a symbol', async () => {
    renderWithProviders(<WatchlistsPage />)
    expect(
      await screen.findByRole('tab', { name: /Watchlist/, selected: true }),
    ).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /SPY/ })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Remove SPY' }))
    expect(await screen.findByRole('tab', { name: /Watchlist 1/ })).toBeInTheDocument()
    expect(store.watchlists[0].symbols).toEqual(['AAPL'])
  })

  it('creates a list and adds a symbol from search', async () => {
    renderWithProviders(<WatchlistsPage />)
    await userEvent.type(await screen.findByLabelText('New watchlist name'), 'Tech')
    await userEvent.click(screen.getByRole('button', { name: 'Create' }))
    expect(await screen.findByRole('tab', { name: /Tech/, selected: true })).toBeInTheDocument()
    expect(screen.getByText(/This list is empty/)).toBeInTheDocument()

    await userEvent.type(screen.getByLabelText('Add a symbol'), 'amaz')
    await userEvent.click(await screen.findByRole('button', { name: /AMZN/ }))
    expect(await screen.findByRole('link', { name: /AMZN/ })).toBeInTheDocument()
  })

  it('renames and deletes a list after confirming', async () => {
    renderWithProviders(<WatchlistsPage />)
    await userEvent.click(await screen.findByRole('tab', { name: /Ideas/ }))
    await userEvent.click(screen.getByRole('button', { name: 'Rename' }))
    const name = screen.getByLabelText('Watchlist name')
    await userEvent.clear(name)
    await userEvent.type(name, 'Later{Enter}')
    expect(await screen.findByRole('tab', { name: /Later/ })).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Delete' }))
    const dialog = screen.getByRole('dialog', { name: 'Delete “Later”?' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Delete' }))
    expect(
      await screen.findByRole('tab', { name: /Watchlist/, selected: true }),
    ).toBeInTheDocument()
    expect(store.watchlists.map((w) => w.name)).toEqual(['Watchlist'])
  })
})

describe('WatchlistsPage with many symbols', () => {
  it('lists every saved symbol even when quotes fail', async () => {
    // Regression: rows came from quotes, so a failed request hid every symbol.
    const symbols = Array.from({ length: 26 }, (_, i) => 'T' + i)
    store.watchlists[0].symbols = symbols
    server.use(http.get('/api/quotes', () => new HttpResponse(null, { status: 500 })))
    renderWithProviders(<WatchlistsPage />)

    const list = await screen.findByRole('list', { name: 'Symbols' })
    expect(within(list).getAllByRole('listitem')).toHaveLength(26)
    expect(within(list).getByRole('button', { name: 'Remove T25' })).toBeInTheDocument()
  })
})
