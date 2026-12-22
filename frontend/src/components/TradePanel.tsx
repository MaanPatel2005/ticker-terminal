import { useState } from 'react'
import { Link } from 'react-router'

import type { Order, OrderSide, OrderType, TimeInForce } from '../api/trading'
import type { GlossaryTerm } from '../help/glossary'
import { useMarketStatus } from '../hooks/overview'
import { useAccount, usePlaceOrder, usePortfolio } from '../hooks/trading'
import { formatPrice, num } from '../lib/format'
import { describeOrder } from '../lib/orders'
import { ConfirmDialog } from './ConfirmDialog'
import { HelpTip } from './HelpTip'
import { Segmented } from './Segmented'

const SIDE_LABEL: Record<OrderSide, string> = {
  buy: 'Buy',
  sell: 'Sell',
  short: 'Short',
  cover: 'Cover',
}
const DONE_LABEL: Record<OrderSide, string> = {
  buy: 'Bought',
  sell: 'Sold',
  short: 'Shorted',
  cover: 'Covered',
}
const SIDE_TERM: Partial<Record<OrderSide, GlossaryTerm>> = {
  short: 'short_selling',
  cover: 'cover',
}
const TYPE_TERM: Record<OrderType, GlossaryTerm> = {
  market: 'market_order',
  limit: 'limit_order',
  stop: 'stop_order',
}
const PAYS = new Set<OrderSide>(['buy', 'cover'])

/** Place paper orders from the stock page's right rail. */
export function TradePanel({ symbol, price }: { symbol: string; price: number }) {
  const [side, setSide] = useState<OrderSide>('buy')
  const [type, setType] = useState<OrderType>('market')
  const [tif, setTif] = useState<TimeInForce>('day')
  const [shares, setShares] = useState('')
  const [orderPrice, setOrderPrice] = useState('')
  const [reviewing, setReviewing] = useState(false)
  const [result, setResult] = useState<Order | null>(null)
  const account = useAccount()
  const portfolio = usePortfolio()
  const status = useMarketStatus()
  const place = usePlaceOrder()

  const quantity = Number.parseInt(shares, 10)
  const validShares =
    Number.isInteger(quantity) && quantity > 0 && String(quantity) === shares.trim()
  const priceValue = Number(orderPrice)
  const needsPrice = type !== 'market'
  const validPrice = !needsPrice || (orderPrice.trim() !== '' && priceValue > 0)
  const valid = validShares && validPrice

  const commission = num(account.data?.commission) ?? 0
  const held = portfolio.data?.positions.find((p) => p.symbol === symbol)?.quantity ?? 0
  const buyingPower = num(portfolio.data?.buying_power)
  const unit = type === 'limit' && validPrice && needsPrice ? priceValue : price
  const pays = PAYS.has(side)
  const estimate = validShares ? unit * quantity + (pays ? commission : -commission) : null
  const closed = status.data ? !status.data.is_open : false
  const description = describeOrder(side, type, orderPrice, tif)

  function clearResult() {
    setResult(null)
    place.reset()
  }

  function submit() {
    place.mutate(
      {
        symbol,
        side,
        quantity,
        type,
        ...(type === 'limit' ? { limit_price: orderPrice } : {}),
        ...(type === 'stop' ? { stop_price: orderPrice } : {}),
        ...(type === 'market' ? {} : { time_in_force: tif }),
      },
      {
        onSuccess: (order) => {
          setResult(order)
          setShares('')
          setOrderPrice('')
          setReviewing(false)
        },
        onError: () => setReviewing(false),
      },
    )
  }

  let footer = (buyingPower == null ? '—' : formatPrice(buyingPower)) + ' buying power'
  if (side === 'sell') footer = Math.max(held, 0) + ' shares owned'
  if (side === 'cover') footer = Math.max(-held, 0) + ' shares short'

  let resultText = ''
  if (result) {
    resultText =
      result.status === 'filled'
        ? DONE_LABEL[result.side] +
          ' ' +
          result.quantity +
          ' ' +
          result.symbol +
          ' at ' +
          formatPrice(num(result.fill_price))
        : 'Order placed: ' +
          result.side +
          ' ' +
          result.quantity +
          ' ' +
          result.symbol +
          ' (' +
          result.type +
          '). It fills when its conditions are met'
  }

  const inputClass =
    'num h-9 w-28 rounded-lg border border-hairline bg-raised px-3 text-right text-sm focus:border-hairline-strong focus:bg-card focus:outline-none'

  return (
    <section
      aria-labelledby="trade"
      className="rounded-2xl border border-hairline bg-card px-5 py-4"
    >
      <h2 id="trade" className="flex items-center gap-1 text-[15px] font-medium">
        Trade {symbol} <HelpTip term="paper_trading" />
      </h2>

      <div className="mt-3 flex items-center gap-1">
        <Segmented
          label="Order side"
          value={side}
          onChange={(v) => {
            setSide(v)
            clearResult()
          }}
          options={(['buy', 'sell', 'short', 'cover'] as const).map((v) => ({
            value: v,
            label: SIDE_LABEL[v],
          }))}
        />
        {SIDE_TERM[side] && <HelpTip term={SIDE_TERM[side]} />}
      </div>

      <dl className="mt-3 divide-y divide-hairline text-sm">
        <div className="flex h-12 items-center justify-between gap-2">
          <dt className="flex items-center gap-1 text-secondary">
            Order type <HelpTip term={TYPE_TERM[type]} />
          </dt>
          <dd>
            <Segmented
              label="Order type"
              value={type}
              onChange={(v) => {
                setType(v)
                clearResult()
              }}
              options={[
                { value: 'market', label: 'Market' },
                { value: 'limit', label: 'Limit' },
                { value: 'stop', label: 'Stop' },
              ]}
            />
          </dd>
        </div>
        {needsPrice && (
          <div className="flex h-12 items-center justify-between gap-4">
            <dt>
              <label htmlFor="order-price" className="text-secondary">
                {type === 'limit' ? 'Limit price' : 'Stop price'}
              </label>
            </dt>
            <dd className="flex items-center gap-1">
              <span className="text-secondary">$</span>
              <input
                id="order-price"
                inputMode="decimal"
                placeholder={price.toFixed(2)}
                value={orderPrice}
                onChange={(e) => {
                  setOrderPrice(e.target.value.replace(/[^0-9.]/g, ''))
                  clearResult()
                }}
                className={inputClass}
              />
            </dd>
          </div>
        )}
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
                clearResult()
              }}
              className={inputClass}
            />
          </dd>
        </div>
        {needsPrice && (
          <div className="flex h-12 items-center justify-between gap-2">
            <dt className="flex items-center gap-1 text-secondary">
              Good for <HelpTip term="time_in_force" />
            </dt>
            <dd>
              <Segmented
                label="Time in force"
                value={tif}
                onChange={setTif}
                options={[
                  { value: 'day', label: 'Day' },
                  { value: 'gtc', label: 'Until cancelled' },
                ]}
              />
            </dd>
          </div>
        )}
        <div className="flex h-11 items-center justify-between">
          <dt className="text-secondary">Market price</dt>
          <dd className="num">{formatPrice(price)}</dd>
        </div>
        <div className="flex h-11 items-center justify-between">
          <dt className="flex items-center gap-1 text-secondary">
            {pays ? 'Estimated cost' : 'Estimated proceeds'} <HelpTip term="commission" />
          </dt>
          <dd className="num font-medium">{estimate == null ? '—' : formatPrice(estimate)}</dd>
        </div>
      </dl>

      <p className="mt-3 text-xs text-secondary">{description}</p>

      <button
        type="button"
        disabled={!valid}
        onClick={() => setReviewing(true)}
        className="mt-3 h-11 w-full rounded-lg bg-accent text-sm font-medium text-accent-contrast transition-opacity duration-150 ease-soft disabled:opacity-40"
      >
        Review order
      </button>

      <p className="mt-3 text-center font-mono text-xs text-muted">{footer}</p>
      {closed && (
        <p className="mt-2 text-center text-xs text-secondary">
          The market is closed. Orders wait and can fill from the next open
        </p>
      )}
      {place.isError && (
        <p role="alert" className="mt-3 text-sm text-down">
          {place.error.message}
        </p>
      )}
      {result && (
        <p role="status" className="mt-3 text-sm text-secondary">
          {resultText}.{' '}
          <Link to="/portfolio" className="underline decoration-hairline-strong underline-offset-4">
            View portfolio
          </Link>
        </p>
      )}

      {reviewing && valid && (
        <ConfirmDialog
          title={SIDE_LABEL[side] + ' ' + quantity + ' ' + symbol + '?'}
          confirmLabel={SIDE_LABEL[side]}
          busy={place.isPending}
          onConfirm={submit}
          onCancel={() => setReviewing(false)}
        >
          <p>
            {type === 'market' ? 'Market' : type === 'limit' ? 'Limit' : 'Stop'} order for{' '}
            {quantity} shares. {description}.
          </p>
          <p className="mt-2">
            {pays ? 'Estimated cost' : 'Estimated proceeds'}, including a {formatPrice(commission)}{' '}
            commission: <span className="num text-text">{formatPrice(estimate)}</span>.
          </p>
          {side === 'short' && (
            <p className="mt-2">
              Shorting holds back cash worth 150% of the position’s value as collateral.
            </p>
          )}
          {closed && (
            <p className="mt-2">The market is closed, so this can fill from the next open.</p>
          )}
          <p className="mt-2">This is paper trading. No real money moves.</p>
        </ConfirmDialog>
      )}
    </section>
  )
}
