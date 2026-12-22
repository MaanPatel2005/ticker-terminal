import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { addAlert, alertsStore } from '../test/alertsStore'
import { renderWithProviders } from '../test/render'
import { AlertsPage } from './AlertsPage'

describe('AlertsPage', () => {
  it('creates an alert from the form', async () => {
    renderWithProviders(<AlertsPage />)
    expect(await screen.findByText(/No active alerts/)).toBeInTheDocument()

    const form = screen.getByRole('form', { name: 'Create alert' })
    await userEvent.type(within(form).getByLabelText('Alert symbol'), 'msft')
    await userEvent.click(within(form).getByRole('button', { name: 'Below' }))
    await userEvent.type(within(form).getByLabelText('Alert price'), '400')
    expect(within(form).getByText('MSFT: Price at or below $400.00.')).toBeInTheDocument()
    await userEvent.click(within(form).getByRole('button', { name: 'Create alert' }))

    const active = await screen.findByRole('region', { name: 'Active' })
    expect(await within(active).findByText('MSFT')).toBeInTheDocument()
    expect(alertsStore.lastCreate).toEqual({
      symbol: 'MSFT',
      condition: 'price_below',
      threshold: '400',
    })
  })

  it('shows how far each alert is from the current price', async () => {
    addAlert({ symbol: 'AAPL', condition: 'price_above', threshold: '250' }) // fake quote: $200
    addAlert({ symbol: 'MSFT', condition: 'price_below', threshold: '300' })
    renderWithProviders(<AlertsPage />)

    expect(await screen.findByText('Now $200.00 · $50.00 away (25.0%)')).toBeInTheDocument()
    expect(screen.getByText(/already met/)).toBeInTheDocument()
  })

  it('re-arms a fired alert and deletes alerts', async () => {
    addAlert({
      symbol: 'NVDA',
      condition: 'day_move',
      threshold: '5',
      active: false,
      triggered_at: new Date().toISOString(),
      trigger_value: '-5.3',
    })
    renderWithProviders(<AlertsPage />)

    const fired = await screen.findByRole('region', { name: 'Fired and paused' })
    expect(fired).toHaveTextContent('Moves today by 5.00%')
    expect(fired).toHaveTextContent('Fired at -5.30%')
    await userEvent.click(within(fired).getByRole('button', { name: 'Re-arm' }))
    const active = await screen.findByRole('region', { name: 'Active' })
    expect(await within(active).findByText('NVDA')).toBeInTheDocument()

    await userEvent.click(within(active).getByRole('button', { name: 'Delete alert for NVDA' }))
    await waitFor(() => expect(alertsStore.alerts).toHaveLength(0))
  })

  it('shows server errors from the form', async () => {
    renderWithProviders(<AlertsPage />)
    const form = await screen.findByRole('form', { name: 'Create alert' })
    await userEvent.type(within(form).getByLabelText('Alert symbol'), 'ZZZZ')
    await userEvent.type(within(form).getByLabelText('Alert price'), '10')
    await userEvent.click(within(form).getByRole('button', { name: 'Create alert' }))
    expect(await within(form).findByRole('alert')).toHaveTextContent('Unknown symbol: ZZZZ')
  })
})
