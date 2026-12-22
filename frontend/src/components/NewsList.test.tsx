import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { makeNews } from '../test/fixtures'
import { NewsList } from './NewsList'

describe('NewsList', () => {
  it('links each headline to the publisher in a new tab', () => {
    render(<NewsList items={makeNews('AAPL', 2)} isError={false} isPending={false} />)

    const link = screen.getByRole('link', { name: /AAPL headline 0/ })
    expect(link).toHaveAttribute('href', 'https://example.com/AAPL/0')
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(link).toHaveTextContent('Reuters · 1h ago')
  })

  it('explains how to get news when it fails', () => {
    render(<NewsList items={undefined} isError isPending={false} />)
    expect(screen.getByText(/Headlines are unavailable right now/)).toHaveTextContent('Finnhub')
  })

  it('shows placeholders while loading', () => {
    render(<NewsList items={undefined} isError={false} isPending />)
    expect(screen.getByRole('list', { name: 'Loading news' })).toBeInTheDocument()
  })
})
