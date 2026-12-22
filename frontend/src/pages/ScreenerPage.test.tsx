import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { screenerStore } from '../test/screenerStore'
import { ScreenerPage } from './ScreenerPage'

/** "5 of 5 stocks match" spans two elements (the count is styled), so match the paragraph. */
const findMatchCount = (text: string) =>
  screen.findByText((_, el) => el?.tagName === 'P' && el.textContent === text)

const symbols = () =>
  within(screen.getByRole('region', { name: 'Results' }))
    .getAllByRole('row')
    .slice(1)
    // The first cell holds the symbol and the name in separate spans.
    .map((r) => r.querySelector('td span')?.textContent)

describe('ScreenerPage', () => {
  it('lists stocks by market cap with the data date', async () => {
    renderWithProviders(<ScreenerPage />)

    expect(await findMatchCount('5 of 5 stocks match')).toBeInTheDocument()
    expect(symbols()).toEqual(['AAPL', 'MSFT', 'JPM', 'XOM', 'VZ'])
    expect(screen.getByRole('status', { name: 'Screener status' })).toHaveTextContent(
      'S&P 500 · 5 stocks · prices from the last close · updated',
    )
    expect(screen.getByRole('link', { name: /AAPL/ })).toHaveAttribute('href', '/stocks/AAPL')
  })

  it('applies a preset and shows its filter values', async () => {
    renderWithProviders(<ScreenerPage />)
    await findMatchCount('5 of 5 stocks match')

    await userEvent.click(screen.getByRole('button', { name: 'Dividend' }))

    expect(await findMatchCount('2 of 5 stocks match')).toBeInTheDocument()
    expect(screen.getByLabelText('Dividend yield minimum')).toHaveValue('3')
    expect(screen.getByRole('button', { name: 'Clear filters (1)' })).toBeEnabled()
  })

  it('converts typed values to API units (market cap in billions)', async () => {
    renderWithProviders(<ScreenerPage />)
    await findMatchCount('5 of 5 stocks match')

    await userEvent.type(screen.getByLabelText('Market cap minimum'), '500')

    expect(await findMatchCount('3 of 5 stocks match')).toBeInTheDocument()
    expect(screenerStore.lastQuery?.ranges.market_cap).toEqual({ min: 500e9 })
  })

  it('filters by sector and sorts by a clicked column', async () => {
    renderWithProviders(<ScreenerPage />)
    await findMatchCount('5 of 5 stocks match')

    await userEvent.click(screen.getByRole('button', { name: 'Information Technology' }))
    expect(await findMatchCount('2 of 5 stocks match')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Information Technology' }))

    await userEvent.click(screen.getByRole('button', { name: /^P\/E/ }))
    await waitFor(() => expect(symbols()).toEqual(['AAPL', 'MSFT', 'XOM', 'JPM', 'VZ']))
    expect(screen.getByRole('columnheader', { name: /P\/E/ })).toHaveAttribute(
      'aria-sort',
      'descending',
    )

    await userEvent.click(screen.getByRole('button', { name: /^P\/E/ }))
    await waitFor(() => expect(symbols()[0]).toBe('VZ'))
  })

  it('saves, loads, and deletes a screen', async () => {
    renderWithProviders(<ScreenerPage />)
    await findMatchCount('5 of 5 stocks match')
    await userEvent.click(screen.getByRole('button', { name: 'Value' }))
    await userEvent.type(screen.getByLabelText('Screen name'), 'Cheap')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    const saved = await screen.findByRole('list', { name: 'Saved screens' })
    await userEvent.click(screen.getByRole('button', { name: /Clear filters/ }))
    expect(await findMatchCount('5 of 5 stocks match')).toBeInTheDocument()

    await userEvent.click(within(saved).getByRole('button', { name: 'Cheap' }))
    expect(await findMatchCount('3 of 5 stocks match')).toBeInTheDocument() // P/E 0.01 to 15

    await userEvent.click(screen.getByRole('button', { name: 'Delete saved screen Cheap' }))
    await waitFor(() =>
      expect(screen.queryByRole('list', { name: 'Saved screens' })).not.toBeInTheDocument(),
    )
  })

  it('explains an empty screener and starts a build', async () => {
    screenerStore.status = { as_of: null, count: 0, building: false, last_error: null }
    renderWithProviders(<ScreenerPage />)

    await userEvent.click(await screen.findByRole('button', { name: 'Build screener data now' }))
    expect(await screen.findAllByText(/Building screener data for 503 stocks/)).not.toHaveLength(0)
  })

  it('says when the last update failed', async () => {
    screenerStore.status = { ...screenerStore.status, last_error: 'Too Many Requests' }
    renderWithProviders(<ScreenerPage />)
    expect(
      await screen.findByText(/The last update failed \(Too Many Requests\)/),
    ).toBeInTheDocument()
  })
})
