import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes, useLocation } from 'react-router'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { TickerSearch } from './TickerSearch'

function Where() {
  return <p data-testid="path">{useLocation().pathname}</p>
}

function setup() {
  return renderWithProviders(
    <>
      <TickerSearch />
      <Routes>
        <Route path="*" element={<Where />} />
      </Routes>
    </>,
  )
}

describe('TickerSearch', () => {
  it('shows matches and opens the chosen one with Enter', async () => {
    setup()
    const box = screen.getByRole('combobox', { name: 'Search stocks and ETFs' })

    await userEvent.type(box, 'a')
    const options = await screen.findAllByRole('option')
    expect(options.map((o) => o.textContent)).toEqual([
      expect.stringContaining('AAPL'),
      expect.stringContaining('AMZN'),
    ])

    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(screen.getByTestId('path')).toHaveTextContent('/stocks/AMZN')
    expect(box).toHaveValue('')
  })

  it('opens a match on click', async () => {
    setup()
    await userEvent.type(screen.getByRole('combobox'), 'spdr')
    await userEvent.click(await screen.findByRole('option', { name: /SPY/ }))
    expect(screen.getByTestId('path')).toHaveTextContent('/stocks/SPY')
  })

  it('keeps a valid selection when Down is pressed before results arrive', async () => {
    // Regression: the selection went to -1 and Enter then threw.
    setup()
    const box = screen.getByRole('combobox')
    await userEvent.type(box, 'a{ArrowDown}') // results are still debouncing here
    await screen.findAllByRole('option')

    await userEvent.keyboard('{Enter}')
    expect(screen.getByTestId('path')).toHaveTextContent('/stocks/AAPL')
  })

  it('focuses with the / shortcut', async () => {
    setup()
    await userEvent.keyboard('/')
    expect(screen.getByRole('combobox')).toHaveFocus()
  })
})
