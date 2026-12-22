import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { ConfirmDialog } from './ConfirmDialog'

describe('ConfirmDialog', () => {
  it('renders outside its parent so sticky sidebars cannot trap it under the chart', () => {
    const { container } = render(
      <div style={{ position: 'sticky' }}>
        <ConfirmDialog
          title="Buy 1 AAPL?"
          confirmLabel="Buy"
          onConfirm={vi.fn()}
          onCancel={vi.fn()}
        >
          Details
        </ConfirmDialog>
      </div>,
    )
    const dialog = screen.getByRole('dialog', { name: 'Buy 1 AAPL?' })
    expect(container.contains(dialog)).toBe(false)
    expect(document.body.contains(dialog)).toBe(true)
  })

  it('confirms, cancels with Escape, and cancels from the backdrop', async () => {
    const onConfirm = vi.fn()
    const onCancel = vi.fn()
    render(
      <ConfirmDialog title="Reset?" confirmLabel="Reset" onConfirm={onConfirm} onCancel={onCancel}>
        Details
      </ConfirmDialog>,
    )
    expect(screen.getByRole('button', { name: 'Reset' })).toHaveFocus()
    await userEvent.click(screen.getByRole('button', { name: 'Reset' }))
    expect(onConfirm).toHaveBeenCalledOnce()
    await userEvent.keyboard('{Escape}')
    expect(onCancel).toHaveBeenCalledTimes(1)
    await userEvent.click(screen.getByRole('dialog').parentElement!)
    expect(onCancel).toHaveBeenCalledTimes(2)
  })
})
