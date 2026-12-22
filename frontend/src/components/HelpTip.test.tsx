import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { HelpTip } from './HelpTip'

describe('HelpTip', () => {
  it('opens an explanation and closes with Escape', async () => {
    render(<HelpTip term="rsi" />)

    await userEvent.click(
      screen.getByRole('button', { name: 'What is Relative Strength Index (RSI)?' }),
    )
    const dialog = screen.getByRole('dialog', { name: 'Relative Strength Index (RSI)' })
    expect(dialog).toHaveTextContent('Why it matters')
    expect(dialog).toHaveTextContent('How it’s calculated')
    expect(dialog).toHaveTextContent('Watch out for')

    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('closes when clicking outside', async () => {
    render(
      <div>
        <HelpTip term="open" />
        <p>outside</p>
      </div>,
    )
    await userEvent.click(screen.getByRole('button', { name: 'What is Open?' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    await userEvent.click(screen.getByText('outside'))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
})
