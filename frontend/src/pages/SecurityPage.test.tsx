import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { Route, Routes } from 'react-router'
import { describe, expect, it } from 'vitest'

import { charts } from '../test/chartMock'
import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { SecurityPage } from './SecurityPage'

function renderAt(symbol: string) {
  return renderWithProviders(
    <Routes>
      <Route path="/stocks/:symbol" element={<SecurityPage />} />
    </Routes>,
    { route: `/stocks/${symbol}` },
  )
}

describe('SecurityPage', () => {
  it('shows the price, change vs previous close, time stamp and key stats', async () => {
    renderAt('aapl')

    expect(await screen.findByRole('heading', { name: 'Apple Inc. · AAPL' })).toBeInTheDocument()
    // Scoped to the price header: the trade panel also shows the market price.
    const header = screen.getByRole('region', { name: 'AAPL price' })
    expect(within(header).getByText('$200.00')).toBeInTheDocument()
    expect(within(header).getByText('+$2.00 (+1.01%)')).toBeInTheDocument()
    expect(within(header).getByText('today')).toBeInTheDocument()
    expect(within(header).getByText(/ET · delayed/)).toBeInTheDocument()

    const stats = screen.getByRole('region', { name: 'Key stats' })
    expect(within(stats).getByText('$4.97T')).toBeInTheDocument()
    expect(within(stats).getByText('38.7M')).toBeInTheDocument()
    expect(within(stats).getByText('$197.50 – $201.00')).toBeInTheDocument()
    expect(await screen.findByTestId('price-chart')).toHaveAttribute('data-mode', 'line')
  })

  it('shows profile stats, about, financials and news for a stock', async () => {
    renderAt('AAPL')

    const stats = await screen.findByRole('region', { name: 'Key stats' })
    expect(await within(stats).findByText('38.09')).toBeInTheDocument() // P/E
    expect(within(stats).getByText('0.33%')).toBeInTheDocument() // dividend yield
    expect(within(stats).getByText('$8.98')).toBeInTheDocument() // EPS

    const about = screen.getByRole('region', { name: 'About' })
    expect(within(about).getByText('Consumer Electronics')).toBeInTheDocument()
    expect(within(about).getByText('167,000')).toBeInTheDocument()
    await userEvent.click(within(about).getByRole('button', { name: 'Show more' }))
    expect(within(about).getByRole('button', { name: 'Show less' })).toBeInTheDocument()

    expect(await screen.findByRole('region', { name: /Financials/ })).toBeInTheDocument()
    const news = screen.getByRole('region', { name: 'News' })
    expect(await within(news).findByText('AAPL headline 0')).toBeInTheDocument()
  })

  it('shows fund facts and no financials for an ETF', async () => {
    renderAt('SPY')

    const about = await screen.findByRole('region', { name: 'About' })
    expect(within(about).getByText('Large Blend')).toBeInTheDocument()
    expect(within(about).getByText('0.09%')).toBeInTheDocument()
    expect(screen.queryByRole('region', { name: /Financials/ })).not.toBeInTheDocument()
    expect(screen.queryByText('Forward P/E')).not.toBeInTheDocument()
  })

  it('requests indicators and switches to candles', async () => {
    const requested: string[] = []
    server.events.on('request:start', ({ request }) => {
      if (request.url.includes('/api/history/')) requested.push(request.url)
    })
    renderAt('AAPL')
    await screen.findByTestId('price-chart')

    await userEvent.click(screen.getByRole('button', { name: 'RSI' }))
    await userEvent.click(screen.getByRole('button', { name: 'Candles' }))

    expect(screen.getByRole('button', { name: 'RSI' })).toHaveAttribute('aria-pressed', 'true')
    await screen.findByTestId('price-chart')
    expect(requested.some((u) => u.includes('indicators=rsi'))).toBe(true)
    expect(screen.getByTestId('price-chart')).toHaveAttribute('data-mode', 'candle')
    server.events.removeAllListeners()
  })

  it('changes range and labels the comparison', async () => {
    renderAt('AAPL')
    await screen.findByTestId('price-chart')

    await userEvent.click(screen.getByRole('button', { name: '1Y' }))

    expect(await screen.findByText('past year')).toBeInTheDocument()
    expect(charts.length).toBeGreaterThan(0)
  })

  it('says when an indicator needs a longer range', async () => {
    // The fake API returns no indicator points, like SMA 200 on a short range.
    renderAt('AAPL')
    await screen.findByTestId('price-chart')

    await userEvent.click(screen.getByRole('button', { name: 'SMA 200' }))

    expect(await screen.findByRole('note')).toHaveTextContent(
      'SMA 200 needs more bars than this range has',
    )
  })

  it('stops loading when a range has no trades', async () => {
    server.use(
      http.get('/api/history/:symbol', () =>
        HttpResponse.json({
          symbol: 'AAPL',
          range: 'YTD',
          interval: '1d',
          bars: [],
          indicators: {},
          source: 'yfinance',
          stale: false,
        }),
      ),
    )
    renderAt('AAPL')
    expect(await screen.findByText('No trades in this range yet')).toBeInTheDocument()
  })

  it('explains unknown symbols', async () => {
    renderAt('ZZZZ')
    expect(await screen.findByRole('heading', { name: 'No match for ZZZZ' })).toBeInTheDocument()
  })

  it('warns when data is stale', async () => {
    server.use(
      http.get('/api/quotes/:symbol', () =>
        HttpResponse.json({
          symbol: 'AAPL',
          name: 'Apple Inc.',
          price: 1,
          change: 0,
          change_percent: 0,
          previous_close: 1,
          open: null,
          day_high: null,
          day_low: null,
          volume: null,
          market_cap: null,
          year_high: null,
          year_low: null,
          currency: 'USD',
          as_of: '2026-06-15T19:55:00Z',
          source: 'yfinance',
          delayed: true,
          stale: true,
        }),
      ),
    )
    renderAt('AAPL')
    expect(await screen.findByText(/source unavailable/)).toBeInTheDocument()
  })
})
