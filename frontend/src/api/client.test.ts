import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { server } from '../test/server'
import { ApiError, apiGet } from './client'

describe('apiGet', () => {
  it('returns parsed JSON on success', async () => {
    server.use(http.get('/api/thing', () => HttpResponse.json({ value: 42 })))

    await expect(apiGet<{ value: number }>('/thing')).resolves.toEqual({ value: 42 })
  })

  it('throws ApiError with the status code on failure', async () => {
    server.use(http.get('/api/thing', () => new HttpResponse(null, { status: 404 })))

    await expect(apiGet('/thing')).rejects.toMatchObject({ name: 'ApiError', status: 404 })
    await expect(apiGet('/thing')).rejects.toBeInstanceOf(ApiError)
  })
})
