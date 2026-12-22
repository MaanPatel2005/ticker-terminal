import { expect, test, type Page } from '@playwright/test'

// These run against the backend in fake data mode (see playwright.config.ts),
// so prices are made up and the market-hours rules decide whether an order
// fills now or waits for the next open. The tests accept either outcome.

async function openStock(page: Page, query: string, symbol: string) {
  await page.goto('/')
  const search = page.getByRole('combobox', { name: 'Search stocks and ETFs' })
  await search.fill(query)
  await page
    .getByRole('option', { name: new RegExp(symbol) })
    .first()
    .click()
  await expect(page).toHaveURL(new RegExp('/stocks/' + symbol + '$'))
  await expect(page.getByRole('region', { name: symbol + ' price' })).toBeVisible()
}

test('the home page loads market data and connects live updates', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Market news' })).toBeVisible()
  await expect(page.getByText('Demo headline 1 about the market').first()).toBeVisible()
  // The status dot's hidden label says when the WebSocket is open.
  await expect(page.getByRole('status').filter({ hasText: 'live updates on' })).toBeAttached()
})

test('search opens a stock page with company details', async ({ page }) => {
  await openStock(page, 'apple', 'AAPL')
  await expect(page.getByRole('heading', { name: 'News' })).toBeVisible()
  await expect(page.getByText(/demo data/).first()).toBeVisible()
})

test('buying a share shows up in the portfolio', async ({ page }) => {
  await openStock(page, 'MSFT', 'MSFT')
  await page.getByLabel('Shares').fill('1')
  await page.getByRole('button', { name: 'Review order' }).click()
  const dialog = page.getByRole('dialog', { name: 'Buy 1 MSFT?' })
  await dialog.getByRole('button', { name: 'Buy' }).click()
  await expect(page.getByText(/Bought 1 MSFT at|Order placed: buy 1 MSFT/)).toBeVisible()

  await page.goto('/portfolio')
  // Filled during market hours, waiting otherwise: either way it is listed.
  const orders = page.locator('section[aria-labelledby="orders"]')
  await expect(orders.getByText('MSFT').first()).toBeVisible()
})

test('a symbol added to a watchlist appears on the watchlists page', async ({ page }) => {
  await openStock(page, 'NVDA', 'NVDA')
  await page.getByRole('button', { name: 'Watchlists' }).click()
  const box = page.getByRole('checkbox', { name: 'Watchlist' })
  // The box is ticked once the server confirms, so click rather than check().
  await box.click()
  await expect(box).toBeChecked()

  await page.goto('/watchlists')
  await expect(page.getByRole('list', { name: 'Symbols' }).getByText('NVDA')).toBeVisible()
})

test('an alert created on a stock page is listed on the alerts page', async ({ page }) => {
  await openStock(page, 'AMZN', 'AMZN')
  await page.getByRole('button', { name: 'Alert' }).click()
  const dialog = page.getByRole('dialog', { name: 'New alert for AMZN' })
  await dialog.getByLabel('Alert price').fill('99999')
  await dialog.getByRole('button', { name: 'Create alert' }).click()
  await expect(dialog.getByRole('status')).toHaveText(/Alert created/)

  await page.goto('/alerts')
  await expect(page.getByRole('button', { name: 'Delete alert for AMZN' })).toBeVisible()
})

test('the screener lists stocks once its data is built', async ({ page }) => {
  await page.goto('/screener')
  // The backend builds screener data at startup; a fresh run may still be busy.
  const results = page.getByRole('region', { name: 'Results' })
  await expect(results.getByRole('row').nth(1)).toBeVisible({ timeout: 45_000 })
})

test('a stock page links to its forecast, scored against naive', async ({ page }) => {
  await openStock(page, 'MSFT', 'MSFT')
  await page.getByRole('main').getByRole('link', { name: 'Forecast' }).click()
  await expect(page).toHaveURL(/\/forecast\?symbol=MSFT/)
  await expect(page.getByRole('heading', { name: 'MSFT', level: 2 })).toBeVisible({
    timeout: 20_000,
  })
  await expect(page.getByRole('status').filter({ hasText: /expects \$/ })).toBeVisible()
  const rows = page.getByRole('table', { name: 'Backtest results' }).getByRole('row')
  await expect(rows).toHaveCount(5)
  await expect(page.getByText('lowest error', { exact: true })).toBeVisible()

  await page.getByRole('button', { name: 'Economy' }).click()
  await expect(page.getByRole('heading', { name: 'Unemployment rate', level: 2 })).toBeVisible({
    timeout: 20_000,
  })
  await expect(page.getByRole('region', { name: /Trend and seasonality/ })).toBeVisible()
})
