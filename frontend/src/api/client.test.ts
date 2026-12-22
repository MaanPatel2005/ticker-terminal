import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { server } from '../test/server'
import { ApiError, apiGet, apiSend } from './client'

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
  it('surfaces FastAPI error details', async () => {
    server.use(
      http.post('/api/thing', () =>
        HttpResponse.json({ detail: 'Not enough cash' }, { status: 422 }),
      ),
      http.patch('/api/thing', () =>
        HttpResponse.json({ detail: [{ msg: 'Too big' }] }, { status: 422 }),
      ),
      http.delete('/api/thing', () => new HttpResponse(null, { status: 204 })),
    )
    await expect(apiSend('POST', '/thing', { a: 1 })).rejects.toThrow('Not enough cash')
    await expect(apiSend('PATCH', '/thing', {})).rejects.toThrow('Too big')
    await expect(apiSend('DELETE', '/thing')).resolves.toBeUndefined()
  })
})
