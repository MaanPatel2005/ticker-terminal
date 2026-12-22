import { screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { BackendStatus } from './BackendStatus'

describe('BackendStatus', () => {
  it('reports a connected API', async () => {
    renderWithProviders(<BackendStatus />)
    expect(await screen.findByText('API connected (v0.1.0)')).toBeInTheDocument()
  })

  it('reports an offline API', async () => {
    server.use(http.get('/api/health', () => new HttpResponse(null, { status: 500 })))
    renderWithProviders(<BackendStatus />)
    expect(await screen.findByText('Backend offline')).toBeInTheDocument()
  })
})
