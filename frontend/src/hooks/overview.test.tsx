import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { server } from '../test/server'
import { SECTORS } from '../test/overviewFixtures'
import { SECTORS_REFRESH_MS, useSectors } from './overview'

describe('useSectors', () => {
  afterEach(() => vi.useRealTimers())

  it('refreshes while the page stays open', async () => {
    // Regression: sector returns were fetched once and then frozen all day.
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let calls = 0
    server.use(
      http.get('/api/market/sectors', () => {
        calls += 1
        return HttpResponse.json(SECTORS)
      }),
    )
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const wrapper = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    )

    const { result } = renderHook(() => useSectors(), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    expect(calls).toBe(1)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(SECTORS_REFRESH_MS + 1000)
    })
    await waitFor(() => expect(calls).toBe(2))
  })
})
