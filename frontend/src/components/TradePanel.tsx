import { useState } from 'react'
import { Link } from 'react-router'

import type { Order, OrderSide } from '../api/trading'
import { useMarketStatus } from '../hooks/overview'
import { useAccount, usePlaceOrder, usePortfolio } from '../hooks/trading'
import { formatPrice, num } from '../lib/format'
import { ConfirmDialog } from './ConfirmDialog'
import { HelpTip } from './HelpTip'
import { Segmented } from './Segmented'

/** Buy or sell shares with a market order, from the stock page's right rail. */
export function TradePanel({ symbol, price }: { symbol: string; price: number }) {
  const [side, setSide] = useState<OrderSide>('buy')
  const [shares, setShares] = useState('')
  const [reviewing, setReviewing] = useState(false)
  const [result, setResult] = useState<Order | null>(null)
  const account = useAccount()
  const portfolio = usePortfolio()
  const status = useMarketStatus()
  const place = usePlaceOrder()

  const quantity = Number.parseInt(shares, 10)
  const valid = Number.isInteger(quantity) && quantity > 0 && String(quantity) === shares.trim()
  const commission = num(account.data?.commission) ?? 0
  const owned = portfolio.data?.positions.find((p) => p.symbol === symbol)?.quantity ?? 0
  const buyingPower = num(portfolio.data?.buying_power)
  const estimate = valid ? price * quantity + (side === 'buy' ? commission : -commission) : null
  const closed = status.data ? !status.data.is_open : false

  function submit() {
    place.mutate(
      { symbol, side, quantity },
      {
        onSuccess: (order) => {
          setResult(order)
          setShares('')
          setReviewing(false)
        },
        onError: () => setReviewing(false),
      },
    )
  }

  return (
    <section
      aria-labelledby="trade"
      className="rounded-2xl border border-hairline bg-card px-5 py-4"
    >
      <div className="flex items-center justify-between">
        <h2 id="trade" className="flex items-center gap-1 text-[15px] font-medium">
          Trade {symbol} <HelpTip term="paper_trading" />
        </h2>
        <Segmented
          label="Order side"
          value={side}
          onChange={(v) => {
            setSide(v)
            setResult(null)
            place.reset()
          }}
          options={[
            { value: 'buy', label: 'Buy' },
            { value: 'sell', label: 'Sell' },
          ]}
        />
      </div>

      <dl className="mt-3 divide-y divide-hairline text-sm">
        <div className="flex h-11 items-center justify-between">
          <dt className="flex items-center gap-1 text-secondary">
            Order type <HelpTip term="market_order" />
          </dt>
          <dd>Market</dd>
        </div>
        <div className="flex h-12 items-center justify-between gap-4">
          <dt>
            <label htmlFor="shares" className="text-secondary">
              Shares
            </label>
          </dt>
          <dd>
            <input
              id="shares"
              inputMode="numeric"
              placeholder="0"
              value={shares}
              onChange={(e) => {
                setShares(e.target.value.replace(/[^0-9]/g, ''))
                setResult(null)
                place.reset()
              }}
              className="num h-9 w-28 rounded-lg border border-hairline bg-raised px-3 text-right text-sm focus:border-hairline-strong focus:bg-card focus:outline-none"
            />
          </dd>
        </div>
        <div className="flex h-11 items-center justify-between">
          <dt className="text-secondary">Market price</dt>
          <dd className="num">{formatPrice(price)}</dd>
        </div>
        <div className="flex h-11 items-center justify-between">
          <dt className="flex items-center gap-1 text-secondary">
            {side === 'buy' ? 'Estimated cost' : 'Estimated proceeds'} <HelpTip term="commission" />
          </dt>
          <dd className="num font-medium">{estimate == null ? '—' : formatPrice(estimate)}</dd>
        </div>
      </dl>

      <button
        type="button"
        disabled={!valid}
        onClick={() => setReviewing(true)}
        className="mt-4 h-11 w-full rounded-lg bg-accent text-sm font-medium text-accent-contrast transition-opacity duration-150 ease-soft disabled:opacity-40"
      >
        Review order
      </button>

      <p className="mt-3 text-center font-mono text-xs text-muted">
        {side === 'buy'
          ? `${buyingPower == null ? '—' : formatPrice(buyingPower)} buying power`
          : `${owned} shares owned`}
      </p>

      {closed && (
        <p className="mt-2 text-center text-xs text-secondary">
          The market is closed. Orders wait and fill at the next open
        </p>
      )}
      {place.isError && (
        <p role="alert" className="mt-3 text-sm text-down">
          {place.error.message}
        </p>
      )}
      {result && (
        <p role="status" className="mt-3 text-sm text-secondary">
          {result.status === 'filled'
            ? `${result.side === 'buy' ? 'Bought' : 'Sold'} ${result.quantity} ${result.symbol} at ${formatPrice(num(result.fill_price))}`
            : `Order queued: ${result.side} ${result.quantity} ${result.symbol} at the next open`}
          .{' '}
          <Link to="/portfolio" className="underline decoration-hairline-strong underline-offset-4">
            View portfolio
          </Link>
        </p>
      )}

      {reviewing && valid && (
        <ConfirmDialog
          title={`${side === 'buy' ? 'Buy' : 'Sell'} ${quantity} ${symbol}?`}
          confirmLabel={side === 'buy' ? 'Buy' : 'Sell'}
          busy={place.isPending}
          onConfirm={submit}
          onCancel={() => setReviewing(false)}
        >
          <p>
            Market order for {quantity} shares at about {formatPrice(price)} each, plus a{' '}
            {formatPrice(commission)} commission.{' '}
            {side === 'buy' ? 'Estimated cost' : 'Estimated proceeds'}:{' '}
            <span className="num text-text">{formatPrice(estimate)}</span>.
          </p>
          {closed && <p className="mt-2">The market is closed, so this fills at the next open.</p>}
          <p className="mt-2">This is paper trading. No real money moves.</p>
        </ConfirmDialog>
      )}
    </section>
  )
}
