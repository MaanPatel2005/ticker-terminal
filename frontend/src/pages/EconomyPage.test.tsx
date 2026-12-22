import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { EconomyPage } from './EconomyPage'

describe('EconomyPage', () => {
  it('draws the yield curve with three dated curves and the spread', async () => {
    renderWithProviders(<EconomyPage />)

    const chart = await screen.findByRole('img', { name: 'Treasury yield curve' })
    // Regression: the y-axis labels were filtered out entirely.
    expect(within(chart).getByText('3.5%')).toBeInTheDocument()
    expect(within(chart).getByText('5.5%')).toBeInTheDocument()
    expect(screen.getByText('Dec 18, 2026')).toBeInTheDocument()
    expect(screen.getByText('1 year ago')).toBeInTheDocument()
    const curve = screen.getByRole('region', { name: /Treasury yield curve/ })
    expect(await within(curve).findByText(/, inverted/)).toBeInTheDocument()
    expect(within(curve).getByText('−0.16 pts')).toBeInTheDocument()
  })

  it('shows indicator cards and the selected history', async () => {
    renderWithProviders(<EconomyPage />)
    const cards = await screen.findByRole('region', { name: 'Indicators' })

    const fed = await within(cards).findByRole('button', { name: /Fed funds rate/ })
    expect(fed).toHaveAttribute('aria-pressed', 'true')
    expect(fed).toHaveTextContent('3.88%')
    expect(fed).toHaveTextContent('−0.12 pts vs Jan 2026')
    expect(
      await screen.findByRole('heading', { name: /Fed funds rate/, level: 2 }),
    ).toBeInTheDocument()
    expect(screen.getByTestId('econ-chart')).toBeInTheDocument()

    await userEvent.click(within(cards).getByRole('button', { name: /Unemployment rate/ }))
    expect(
      await screen.findByRole('heading', { name: /Unemployment rate/, level: 2 }),
    ).toBeInTheDocument()
    expect(screen.getByText(/Monthly · Source: FRED/)).toBeInTheDocument()
  })
})
