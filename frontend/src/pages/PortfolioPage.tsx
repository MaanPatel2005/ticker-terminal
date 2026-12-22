import { Link } from 'react-router'

import type { Order } from '../api/trading'
import { HelpTip } from '../components/HelpTip'
import { PerformanceSection } from '../components/PerformanceSection'
import { useCancelOrder, useOrders, usePortfolio, useTransactions } from '../hooks/trading'
import {
  formatPercent,
  formatPrice,
  formatRelative,
  formatSignedPrice,
  num,
  trendClass,
} from '../lib/format'

const STATUS_CLASS: Record<Order['status'], string> = {
  pending: 'text-warn',
  filled: 'text-secondary',
  cancelled: 'text-muted',
  rejected: 'text-down',
  expired: 'text-muted',
}

/** "limit $95.00 · until cancelled" or "stop $90.00 · day". */
function orderTerms(o: Order): string {
  const price = o.type === 'limit' ? o.limit_price : o.type === 'stop' ? o.stop_price : null
  const kind = price ? o.type + ' ' + formatPrice(num(price)) : 'market'
  const tif = o.time_in_force === 'gtc' ? 'until cancelled' : 'day'
  return kind + ' · ' + tif
}

/** The paper account: value, positions, orders, and history. */
export function PortfolioPage() {
  const portfolio = usePortfolio()
  const orders = useOrders()
  const transactions = useTransactions()
  const cancel = useCancelOrder()
  const p = portfolio.data

  if (portfolio.isError) {
    return <p className="text-sm text-muted">The portfolio is unavailable right now</p>
  }
  if (!p) return <div aria-label="Loading portfolio" className="h-64 rounded-xl bg-raised" />

  const totalReturn = num(p.total_return) ?? 0
  const dayChange = num(p.day_change) ?? 0
  const pending = (orders.data ?? []).filter((o) => o.status === 'pending')
  const recent = (orders.data ?? []).filter((o) => o.status !== 'pending').slice(0, 20)

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">
        <p className="flex items-center gap-1 text-sm text-secondary">
          Paper account value <HelpTip term="account_value" />
        </p>
        <h1 className="num mt-1 text-5xl leading-[1.05] font-medium tracking-[-0.02em]">
          {formatPrice(num(p.equity))}
        </h1>
        <p className="num mt-2 flex flex-wrap items-center gap-x-2 text-sm">
          <span className={trendClass(totalReturn)}>
            {formatSignedPrice(totalReturn)} ({formatPercent(num(p.total_return_percent) ?? 0)})
          </span>
          <span className="text-secondary">since start</span>
          <HelpTip term="total_return" />
          <span className={`ml-3 ${trendClass(dayChange)}`}>{formatSignedPrice(dayChange)}</span>
          <span className="text-secondary">today</span>
        </p>

        <PerformanceSection />

        {/* Positions */}
        <section aria-labelledby="positions" className="mt-10">
          <h2 id="positions" className="text-xl font-medium">
            Positions
          </h2>
          {p.positions.length === 0 ? (
            <p className="mt-3 text-sm text-secondary">
              No positions yet. Search for a stock and use the Trade panel to buy your first shares
            </p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[720px] text-sm">
                <thead>
                  <tr className="h-10 border-b border-hairline text-left text-secondary">
                    <th scope="col" className="font-normal">
                      Symbol
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Shares
                    </th>
                    <th scope="col" className="text-right font-normal">
                      <span className="inline-flex items-center gap-1">
                        Avg cost <HelpTip term="avg_cost" />
                      </span>
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Price
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Market value
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Today
                    </th>
                    <th scope="col" className="text-right font-normal">
                      <span className="inline-flex items-center gap-1">
                        Total gain <HelpTip term="unrealized_pnl" />
                      </span>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {p.positions.map((pos) => {
                    const pnl = num(pos.unrealized_pnl)
                    const day = num(pos.day_change)
                    return (
                      <tr key={pos.symbol} className="h-14">
                        <td>
                          <Link to={`/stocks/${pos.symbol}`} className="block hover:underline">
                            <span className="block font-medium">
                              {pos.symbol}
                              {pos.side === 'short' && (
                                <span className="ml-2 rounded border border-hairline-strong px-1 font-mono text-[11px] font-normal text-secondary">
                                  short
                                </span>
                              )}
                            </span>
                            <span className="block truncate text-xs text-secondary">
                              {pos.name}
                            </span>
                          </Link>
                        </td>
                        <td className="num text-right">{pos.quantity}</td>
                        <td className="num text-right">{formatPrice(num(pos.avg_cost))}</td>
                        <td className="num text-right">{formatPrice(num(pos.price))}</td>
                        <td className="num text-right">{formatPrice(num(pos.market_value))}</td>
                        <td className={`num text-right ${trendClass(day ?? 0)}`}>
                          {day == null ? '—' : formatSignedPrice(day)}
                        </td>
                        <td className={`num text-right ${trendClass(pnl ?? 0)}`}>
                          {pnl == null
                            ? '—'
                            : `${formatSignedPrice(pnl)} (${formatPercent(num(pos.unrealized_pnl_percent) ?? 0)})`}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* Orders */}
        <section aria-labelledby="orders" className="mt-12">
          <h2 id="orders" className="flex items-center gap-1 text-xl font-medium">
            Orders <HelpTip term="order_status" />
          </h2>
          {pending.length > 0 && (
            <ul aria-label="Pending orders" className="mt-3 divide-y divide-hairline">
              {pending.map((o) => (
                <li key={o.id} className="flex h-12 items-center justify-between text-sm">
                  <span>
                    <span className="capitalize">{o.side}</span> {o.quantity} {o.symbol} ·{' '}
                    {orderTerms(o)}
                    {o.triggered_at ? ' · triggered' : ''} ·{' '}
                    <span className="text-warn">waiting</span>
                  </span>
                  <button
                    type="button"
                    onClick={() => cancel.mutate(o.id)}
                    className="h-8 rounded-lg px-3 text-secondary transition-colors duration-150 ease-soft hover:bg-raised hover:text-text"
                  >
                    Cancel
                  </button>
                </li>
              ))}
            </ul>
          )}
          {recent.length === 0 && pending.length === 0 ? (
            <p className="mt-3 text-sm text-secondary">No orders yet</p>
          ) : (
            <ul aria-label="Recent orders" className="mt-3 divide-y divide-hairline">
              {recent.map((o) => (
                <li
                  key={o.id}
                  className="flex min-h-12 items-center justify-between gap-4 py-2 text-sm"
                >
                  <span>
                    <span className="capitalize">{o.side}</span> {o.quantity}{' '}
                    <Link to={`/stocks/${o.symbol}`} className="hover:underline">
                      {o.symbol}
                    </Link>
                    {o.fill_price ? (
                      <span className="num"> at {formatPrice(num(o.fill_price))}</span>
                    ) : (
                      <span className="text-secondary"> · {orderTerms(o)}</span>
                    )}
                    {o.reject_reason && (
                      <span className="block text-xs text-muted">{o.reject_reason}</span>
                    )}
                  </span>
                  <span className="shrink-0 font-mono text-xs">
                    <span className={STATUS_CLASS[o.status]}>{o.status}</span>
                    <span className="text-muted">
                      {' '}
                      · {formatRelative(new Date(o.filled_at ?? o.created_at))}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* History */}
        <section aria-labelledby="history" className="mt-12">
          <h2 id="history" className="flex items-center gap-1 text-xl font-medium">
            History <HelpTip term="realized_pnl" />
          </h2>
          {!transactions.data?.length ? (
            <p className="mt-3 text-sm text-secondary">No trades yet</p>
          ) : (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead>
                  <tr className="h-10 border-b border-hairline text-left text-secondary">
                    <th scope="col" className="font-normal">
                      Date
                    </th>
                    <th scope="col" className="font-normal">
                      Trade
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Price
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Commission
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Realized
                    </th>
                    <th scope="col" className="text-right font-normal">
                      Cash after
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {transactions.data.map((t) => {
                    const realized = num(t.realized_pnl)
                    return (
                      <tr key={t.id} className="h-11">
                        <td className="font-mono text-xs text-muted">
                          {formatRelative(new Date(t.executed_at))}
                        </td>
                        <td>
                          <span className="capitalize">{t.side}</span> {t.quantity} {t.symbol}
                        </td>
                        <td className="num text-right">{formatPrice(num(t.price))}</td>
                        <td className="num text-right">{formatPrice(num(t.commission))}</td>
                        <td className={`num text-right ${trendClass(realized ?? 0)}`}>
                          {realized == null ? '—' : formatSignedPrice(realized)}
                        </td>
                        <td className="num text-right">{formatPrice(num(t.cash_after))}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </div>

      <aside className="lg:sticky lg:top-24 lg:self-start">
        <section
          aria-labelledby="balances"
          className="rounded-2xl border border-hairline bg-card px-5 py-4"
        >
          <h2 id="balances" className="text-[15px] font-medium">
            Balances
          </h2>
          <dl className="mt-2 divide-y divide-hairline text-sm">
            {[
              ['Cash', p.cash, null],
              ['Buying power', p.buying_power, 'buying_power'],
              ['Short collateral', p.short_collateral, 'short_collateral'],
              ['Positions value', p.positions_value, null],
              ['Realized gain/loss', p.realized_pnl, 'realized_pnl'],
              ['Starting cash', p.starting_cash, null],
            ].map(([label, value, term]) => (
              <div key={label} className="flex h-11 items-center justify-between">
                <dt className="flex items-center gap-1 text-secondary">
                  {label}
                  {term && (
                    <HelpTip term={term as 'buying_power' | 'realized_pnl' | 'short_collateral'} />
                  )}
                </dt>
                <dd className="num">{formatPrice(num(value))}</dd>
              </div>
            ))}
          </dl>
          <Link
            to="/settings"
            className="mt-3 inline-block font-mono text-xs text-muted underline decoration-hairline-strong underline-offset-4 hover:text-text"
          >
            Reset account or change commission
          </Link>
        </section>
      </aside>
    </div>
  )
}
