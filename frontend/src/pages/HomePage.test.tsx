import { screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { HomePage } from './HomePage'

describe('HomePage', () => {
  it('shows the S&P 500 snapshot, ranked sectors and popular tickers', async () => {
    renderWithProviders(<HomePage />)

    expect(await screen.findByText(/S&P 500 · SPY/)).toBeInTheDocument()
    expect(await screen.findByTestId('price-chart')).toBeInTheDocument()

    const sectors = screen.getByRole('region', { name: /Sectors today/ })
    const rows = await within(sectors).findAllByRole('link')
    expect(rows).toHaveLength(11)
    // The fake API gives XLC the biggest gain (+4.00%) and XLRE the biggest loss.
    expect(rows[0]).toHaveTextContent('Communication services')
    expect(rows[0]).toHaveTextContent('+4.00%')
    expect(rows[10]).toHaveTextContent('Real estate')
    expect(rows[10]).toHaveTextContent('\u22124.50%')

    const news = screen.getByRole('region', { name: 'Market news' })
    expect(await within(news).findByText('Market headline 0')).toBeInTheDocument()

    const popular = screen.getByRole('region', { name: 'Popular' })
    expect(await within(popular).findByText('NVDA')).toBeInTheDocument()
    expect(within(popular).getAllByRole('link')).toHaveLength(8)
  })
  it('shows a message instead of loading rows when no quotes come back', async () => {
    server.use(http.get('/api/quotes', () => HttpResponse.json([])))
    renderWithProviders(<HomePage />)

    const messages = await screen.findAllByText('Quotes are unavailable right now')
    expect(messages).toHaveLength(2) // sectors and popular
  })
})

describe('HomePage account card', () => {
  it('summarizes the paper account and links to the portfolio', async () => {
    renderWithProviders(<HomePage />)
    const card = await screen.findByRole('region', { name: 'Paper account' })
    expect(await within(card).findByText('$100,000.00')).toBeInTheDocument()
    expect(card).toHaveTextContent('+$20.00 today')
    expect(within(card).getByRole('link', { name: 'View portfolio' })).toHaveAttribute(
      'href',
      '/portfolio',
    )
  })
})
