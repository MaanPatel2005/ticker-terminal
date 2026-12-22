import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { alertsStore } from '../test/alertsStore'
import { renderWithProviders } from '../test/render'
import { AlertMenu } from './AlertMenu'

describe('AlertMenu', () => {
  it('creates an alert for the page symbol and warns when it is already met', async () => {
    renderWithProviders(<AlertMenu symbol="AAPL" price={200} />)
    await userEvent.click(screen.getByRole('button', { name: 'Alert' }))
    const dialog = screen.getByRole('dialog', { name: 'New alert for AAPL' })
    expect(within(dialog).queryByLabelText('Alert symbol')).not.toBeInTheDocument()

    await userEvent.type(within(dialog).getByLabelText('Alert price'), '150')
    expect(
      within(dialog).getByText(/already there, so this fires at the next check/),
    ).toBeInTheDocument()

    await userEvent.click(within(dialog).getByRole('button', { name: 'Moves today' }))
    await userEvent.clear(within(dialog).getByLabelText('Percent move'))
    await userEvent.type(within(dialog).getByLabelText('Percent move'), '4')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Create alert' }))

    expect(await within(dialog).findByRole('status')).toHaveTextContent('Alert created')
    expect(alertsStore.lastCreate).toEqual({
      symbol: 'AAPL',
      condition: 'day_move',
      threshold: '4',
    })
  })
})

describe('AlertMenu decimal input', () => {
  it('sends 0.5 when the user types 0,5', async () => {
    renderWithProviders(<AlertMenu symbol="AAPL" price={200} />)
    await userEvent.click(screen.getByRole('button', { name: 'Alert' }))
    const dialog = screen.getByRole('dialog', { name: 'New alert for AAPL' })
    await userEvent.click(within(dialog).getByRole('button', { name: 'Moves today' }))
    await userEvent.type(within(dialog).getByLabelText('Percent move'), '0,5')
    expect(within(dialog).getByText(/Moves today by 0.50%/)).toBeInTheDocument()
    await userEvent.click(within(dialog).getByRole('button', { name: 'Create alert' }))
    await within(dialog).findByRole('status')
    expect(alertsStore.lastCreate).toEqual({
      symbol: 'AAPL',
      condition: 'day_move',
      threshold: '0.5',
    })
  })

  it('refuses two separators with a visible message', async () => {
    renderWithProviders(<AlertMenu symbol="AAPL" price={200} />)
    await userEvent.click(screen.getByRole('button', { name: 'Alert' }))
    const dialog = screen.getByRole('dialog', { name: 'New alert for AAPL' })
    await userEvent.type(within(dialog).getByLabelText('Alert price'), '1,000.50')
    expect(within(dialog).getByRole('alert')).toHaveTextContent('Use a single decimal point')
    expect(within(dialog).getByRole('button', { name: 'Create alert' })).toBeDisabled()
  })
})
