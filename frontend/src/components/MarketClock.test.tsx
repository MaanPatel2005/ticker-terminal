import { screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { STATUS } from '../test/overviewFixtures'
import { MarketClock } from './MarketClock'

describe('MarketClock', () => {
  it('counts down to the close while the market is open', async () => {
    renderWithProviders(<MarketClock />)
    expect(await screen.findByRole('status', { name: 'Market status' })).toHaveTextContent(
      /Market open · closes in 2h (9|10)m/,
    )
  })

  it('counts down to the next open when closed', async () => {
    server.use(
      http.get('/api/market/status', () =>
        HttpResponse.json({ ...STATUS, state: 'closed', is_open: false }),
      ),
    )
    renderWithProviders(<MarketClock />)
    expect(await screen.findByRole('status', { name: 'Market status' })).toHaveTextContent(
      /Market closed · opens in 19h 59m|Market closed · opens in 20h 0m/,
    )
  })
})
