import { screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { BackendStatus } from './BackendStatus'

describe('BackendStatus', () => {
  it('shows the API version when the backend is healthy', async () => {
    renderWithProviders(<BackendStatus />)

    expect(await screen.findByText('API v0.0.1')).toBeInTheDocument()
  })

  it('shows offline when the backend errors', async () => {
    server.use(http.get('/api/health', () => new HttpResponse(null, { status: 500 })))

    renderWithProviders(<BackendStatus />)

    expect(await screen.findByText('Backend offline')).toBeInTheDocument()
  })
})
