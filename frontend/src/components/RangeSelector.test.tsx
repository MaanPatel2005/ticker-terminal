import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { RangeSelector } from './RangeSelector'

describe('RangeSelector', () => {
  it('marks the active range and reports clicks', async () => {
    const onChange = vi.fn()
    render(<RangeSelector value="1D" onChange={onChange} />)

    expect(screen.getByRole('button', { name: '1D' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: '1Y' })).toHaveAttribute('aria-pressed', 'false')

    await userEvent.click(screen.getByRole('button', { name: '1Y' }))

    expect(onChange).toHaveBeenCalledWith('1Y')
  })
})
