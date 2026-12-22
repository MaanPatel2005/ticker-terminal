import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { store } from '../test/tradingStore'
import { SettingsPage } from './SettingsPage'

describe('SettingsPage', () => {
  it('saves the commission and shows server validation errors', async () => {
    renderWithProviders(<SettingsPage />)
    const input = await screen.findByLabelText('Commission per trade')
    await screen.findByDisplayValue('1.00')

    await userEvent.clear(input)
    await userEvent.type(input, '0')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByText('Commission set to $0.00')).toBeInTheDocument()

    await userEvent.clear(input)
    await userEvent.type(input, '99')
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('less than or equal to 50')
  })

  it('resets the account after confirming', async () => {
    renderWithProviders(<SettingsPage />)
    const cash = await screen.findByLabelText('Starting cash $')
    await userEvent.clear(cash)
    await userEvent.type(cash, '25000')
    await userEvent.click(screen.getByRole('button', { name: 'Reset account' }))

    const dialog = screen.getByRole('dialog', { name: 'Reset your paper account?' })
    expect(dialog).toHaveTextContent('$25,000.00')
    await userEvent.click(within(dialog).getByRole('button', { name: 'Reset' }))
    expect(await screen.findByText('Account reset with $25,000.00')).toBeInTheDocument()
    expect(store.account.cash).toBe('25000.00')
  })
})
