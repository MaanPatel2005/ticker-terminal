import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { NOTIFICATION_POLL_MS } from '../hooks/alerts'
import { addNotification, alertsStore } from '../test/alertsStore'

/**
 * The bell renders before its first fetch returns. Notifications added before that
 * fetch count as "already there" (no pop-up), so pop-up tests must wait for it.
 */
async function waitForFirstFetch() {
  await screen.findByRole('button', { name: 'Notifications' })
  await waitFor(() => expect(alertsStore.notificationFetches).toBeGreaterThan(0))
  await act(async () => {}) // let the effect record what was there at load
}
import { renderWithProviders } from '../test/render'
import { NotificationBell } from './NotificationBell'

describe('NotificationBell', () => {
  afterEach(() => vi.useRealTimers())

  it('shows the unread count and lists notifications', async () => {
    addNotification('AAPL is above $250.00')
    addNotification('MSFT is below $400.00', true, 'MSFT')
    renderWithProviders(<NotificationBell />)

    const bell = await screen.findByRole('button', { name: 'Notifications, 1 unread' })
    await userEvent.click(bell)
    const panel = screen.getByRole('dialog', { name: 'Notifications' })
    expect(within(panel).getByText('MSFT is below $400.00')).toBeInTheDocument()
    expect(within(panel).getByRole('link', { name: /AAPL is above/ })).toHaveAttribute(
      'href',
      '/stocks/AAPL',
    )

    await userEvent.click(within(panel).getByRole('button', { name: 'Mark all read' }))
    expect(await screen.findByRole('button', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('opening a notification marks it read', async () => {
    const note = addNotification('AAPL is above $250.00')
    renderWithProviders(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /1 unread/ }))
    await userEvent.click(screen.getByRole('link', { name: /AAPL is above/ }))
    await waitFor(() => expect(alertsStore.notifications[0].read_at).not.toBeNull())
    expect(note.id).toBe(alertsStore.notifications[0].id)
  })

  it('explains an empty list', async () => {
    renderWithProviders(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: 'Notifications' }))
    expect(screen.getByText(/No notifications yet/)).toBeInTheDocument()
  })

  it('pops up alerts that fire while the app is open, but not older ones', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    addNotification('Old alert')
    renderWithProviders(<NotificationBell />)
    await screen.findByRole('button', { name: /1 unread/ })
    expect(screen.queryByRole('list', { name: 'New alerts' })).not.toBeInTheDocument()

    addNotification('NVDA is up 5.10% today', false, 'NVDA')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(NOTIFICATION_POLL_MS + 100)
    })

    const toasts = await screen.findByRole('list', { name: 'New alerts' })
    expect(toasts).toHaveTextContent('NVDA is up 5.10% today')
    expect(toasts).not.toHaveTextContent('Old alert')
    await userEvent.click(within(toasts).getByRole('button', { name: 'Dismiss' }))
    expect(screen.queryByRole('list', { name: 'New alerts' })).not.toBeInTheDocument()
  })
})

describe('NotificationBell pop-ups (review of #11)', () => {
  afterEach(() => vi.useRealTimers())

  it('renders pop-ups outside the header so they stay on screen', async () => {
    // Regression: the header's backdrop blur pushed the fixed pop-up off the top.
    vi.useFakeTimers({ shouldAdvanceTime: true })
    renderWithProviders(
      <header data-testid="header">
        <NotificationBell />
      </header>,
    )
    await waitForFirstFetch()
    addNotification('AAPL is above $250.00')
    await act(async () => {
      await vi.advanceTimersByTimeAsync(NOTIFICATION_POLL_MS + 100)
    })
    const toasts = await screen.findByRole('list', { name: 'New alerts' })
    expect(toasts.parentElement).toBe(document.body)
    expect(screen.getByTestId('header')).not.toContainElement(toasts)
  })

  it('queues bursts so every alert gets a pop-up', async () => {
    // Regression: only three of four simultaneous alerts ever popped up.
    vi.useFakeTimers({ shouldAdvanceTime: true })
    renderWithProviders(<NotificationBell />)
    await waitForFirstFetch()
    for (const symbol of ['A', 'B', 'C', 'D']) addNotification(symbol + ' fired', false, symbol)
    await act(async () => {
      await vi.advanceTimersByTimeAsync(NOTIFICATION_POLL_MS + 100)
    })

    const toasts = await screen.findByRole('list', { name: 'New alerts' })
    expect(
      within(toasts)
        .getAllByRole('status')
        .map((t) => t.textContent),
    ).toEqual([
      expect.stringContaining('A fired'),
      expect.stringContaining('B fired'),
      expect.stringContaining('C fired'),
    ])
    await userEvent.click(within(toasts).getAllByRole('button', { name: 'Dismiss' })[0])
    expect(await within(toasts).findByText('D fired')).toBeInTheDocument()
  })
})
