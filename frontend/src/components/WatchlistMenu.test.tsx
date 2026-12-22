import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { store } from '../test/tradingStore'
import { WatchlistMenu } from './WatchlistMenu'

describe('WatchlistMenu', () => {
  it('ticks lists the symbol is in and toggles membership', async () => {
    renderWithProviders(<WatchlistMenu symbol="AAPL" />)
    await userEvent.click(await screen.findByRole('button', { name: 'Watchlists' }))

    const watchlist = await screen.findByRole('checkbox', { name: 'Watchlist' })
    const ideas = screen.getByRole('checkbox', { name: 'Ideas' })
    expect(watchlist).toBeChecked()
    expect(ideas).not.toBeChecked()

    await userEvent.click(ideas)
    expect(
      await screen.findByRole('checkbox', { name: 'Ideas', checked: true }),
    ).toBeInTheDocument()
    expect(store.watchlists[1].symbols).toEqual(['AAPL'])
  })
})
