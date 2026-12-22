import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { describe, expect, it } from 'vitest'

import { formatError, formatShare, formatValue } from '../lib/forecast'
import { charts } from '../test/chartMock'
import { stockForecast } from '../test/forecastFixtures'
import { renderWithProviders } from '../test/render'
import { server } from '../test/server'
import { ForecastPage } from './ForecastPage'

const lastChart = () => charts.filter((c) => !c.removed).at(-1)!

describe('ForecastPage', () => {
  it('forecasts the stock in the address, with the best model selected', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast?symbol=aapl' })

    expect(await screen.findByRole('heading', { name: 'AAPL', level: 2 })).toBeInTheDocument()
    const models = screen.getByRole('group', { name: 'Model' })
    expect(within(models).getByRole('button', { name: 'Naive' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(screen.getByRole('status')).toHaveTextContent(
      'Naive expects $201.00 by Dec 24, 2026, with a 80% range of $192.00 to $210.00',
    )
    // The honest verdict for prices that behave like a random walk.
    expect(screen.getByText(/No model beat the naive forecast for AAPL/)).toBeInTheDocument()
    expect(screen.getByText(/Tested 5 times, 21 trading days ahead/)).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Horizon' })).toHaveTextContent('1 month')
  })

  it('draws history plus the chosen model and its interval', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast?symbol=AAPL' })
    await screen.findByRole('img', { name: 'Naive forecast chart' })
    const [history, upper, lower, mean] = lastChart().series
    expect(history.data).toHaveLength(2)
    // Forecast lines start at the last actual value so they join the history.
    expect(mean.data[0]).toEqual({ time: '2026-12-22', value: 200 })
    expect(mean.data.at(-1)).toEqual({ time: '2026-12-24', value: 201 })
    expect(upper.data.at(-1)).toEqual({ time: '2026-12-24', value: 210 })
    expect(lower.data.at(-1)).toEqual({ time: '2026-12-24', value: 192 })

    await userEvent.click(screen.getByRole('button', { name: 'ARIMA' }))
    expect(await screen.findByRole('img', { name: 'ARIMA forecast chart' })).toBeInTheDocument()
    expect(screen.getByText('ARIMA(1,1,0) with drift, picked by AIC')).toBeInTheDocument()
  })

  it('scores every model against naive in the backtest table', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast?symbol=AAPL' })
    const table = await screen.findByRole('table', { name: 'Backtest results' })
    const rows = within(table).getAllByRole('row')
    expect(rows).toHaveLength(5)
    expect(rows[1]).toHaveTextContent('Naive')
    expect(rows[1]).toHaveTextContent('lowest error')
    expect(rows[1]).toHaveTextContent('$9.00')
    expect(rows[1]).toHaveTextContent('baseline')
    expect(rows[2]).toHaveTextContent('−4%')
    expect(rows[2]).toHaveTextContent('80%')
  })

  it('switches symbol and horizon', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast' })
    expect(await screen.findByRole('heading', { name: 'SPY', level: 2 })).toBeInTheDocument()
    const box = screen.getByLabelText('Symbol')
    await userEvent.clear(box)
    await userEvent.type(box, 'msft{Enter}')
    expect(await screen.findByRole('heading', { name: 'MSFT', level: 2 })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: '3 months' }))
    expect(await screen.findByText(/63 trading days ahead/)).toBeInTheDocument()
  })

  it('does not call a tiny edge over naive a win', async () => {
    const data = stockForecast()
    data.best = 'ets'
    data.models[2].backtest.skill = 0.01
    server.use(http.get('/api/forecast/stock/:symbol', () => HttpResponse.json(data)))
    renderWithProviders(<ForecastPage />, { route: '/forecast?symbol=AAPL' })
    expect(
      await screen.findByText(
        /Exponential smoothing had the lowest error, but only 1% less than naive: essentially no better/,
      ),
    ).toBeInTheDocument()
  })

  it('shows the reason when a forecast is not possible', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast?symbol=ZZZZ' })
    expect(await screen.findByRole('alert')).toHaveTextContent('Unknown symbol: ZZZZ')
  })

  it('forecasts economic series with a trend and seasonality breakdown', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast?kind=econ' })
    expect(
      await screen.findByRole('heading', { name: 'Unemployment rate', level: 2 }),
    ).toBeInTheDocument()
    expect(
      screen.getByText(/Exponential smoothing had the lowest error, 35% less than naive/),
    ).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent(
      'Exponential smoothing expects 5.30% by Dec 2026',
    )
    const breakdown = screen.getByRole('region', { name: /Trend and seasonality/ })
    expect(breakdown).toHaveTextContent('Trend strength 0.97, seasonal strength 0.08')
    expect(
      within(breakdown)
        .getAllByRole('img')
        .map((c) => c.getAttribute('aria-label')),
    ).toEqual(['Trend component chart', 'Seasonal component chart', 'Remainder component chart'])
  })

  it('offers quarterly horizons for GDP', async () => {
    renderWithProviders(<ForecastPage />, { route: '/forecast?kind=econ' })
    await screen.findByRole('heading', { name: 'Unemployment rate', level: 2 })
    await userEvent.click(screen.getByRole('button', { name: 'GDP growth' }))
    const horizons = screen.getByRole('group', { name: 'Horizon' })
    expect(
      within(horizons)
        .getAllByRole('button')
        .map((b) => b.textContent),
    ).toEqual(['1 year', '2 years'])
    expect(within(horizons).getByRole('button', { name: '2 years' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
  })
})

describe('forecast formatting', () => {
  it('formats values and errors in the series units', () => {
    expect(formatValue(12.5, '$')).toBe('$12.50')
    expect(formatValue(4.123, '%')).toBe('4.12%')
    expect(formatValue(-0.5, 'pts')).toBe('-0.50 pts')
    // An error on a percent series is a difference: percentage points.
    expect(formatError(0.25, '%')).toBe('0.25 pts')
    expect(formatError(null, '$')).toBe('—')
  })

  it('never shows a negative zero percent', () => {
    expect(formatShare(-0.004, true)).toBe('0%')
    expect(formatShare(0.123, true)).toBe('+12%')
    expect(formatShare(-0.04, true)).toBe('−4%')
    expect(formatShare(0.8)).toBe('80%')
    expect(formatShare(null)).toBe('—')
  })
})
