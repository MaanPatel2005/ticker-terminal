import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { FinancialsSection } from './FinancialsSection'

describe('FinancialsSection', () => {
  it('shows the income statement with periods, values and source', async () => {
    renderWithProviders(<FinancialsSection symbol="AAPL" />)

    const table = await screen.findByRole('table')
    expect(
      within(table).getByRole('columnheader', { name: 'Fiscal year ending' }),
    ).toBeInTheDocument()
    expect(within(table).getByRole('columnheader', { name: 'Sep 2026' })).toBeInTheDocument()
    const revenue = within(table).getByRole('row', { name: /Revenue/ })
    expect(revenue).toHaveTextContent('$416.20B')
    expect(within(table).getByRole('row', { name: /EPS/ })).toHaveTextContent('$7.46')
    expect(screen.getByText(/Source: SEC EDGAR filings/)).toBeInTheDocument()
  })

  it('switches statement and period', async () => {
    renderWithProviders(<FinancialsSection symbol="AAPL" />)
    await screen.findByRole('table')

    await userEvent.click(screen.getByRole('button', { name: 'Cash flow' }))
    await userEvent.click(screen.getByRole('button', { name: 'Quarterly' }))

    const table = await screen.findByRole('table')
    expect(
      await within(table).findByRole('columnheader', { name: 'Quarter ending' }),
    ).toBeInTheDocument()
    expect(within(table).getByRole('row', { name: /Capital expenditures/ })).toHaveTextContent(
      '−$9.04B',
    )
  })

  it('explains when statements are unavailable', async () => {
    server.use(
      http.get('/api/company/:symbol/financials', () => new HttpResponse(null, { status: 503 })),
    )
    renderWithProviders(<FinancialsSection symbol="AAPL" />)
    // The hook retries a server error once (after ~1s) before giving up.
    expect(
      await screen.findByText(
        'Financial statements are unavailable right now',
        {},
        { timeout: 4000 },
      ),
    ).toBeInTheDocument()
  })
})
