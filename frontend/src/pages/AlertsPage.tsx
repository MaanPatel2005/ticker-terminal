import { Link } from 'react-router'

import type { Alert } from '../api/alerts'
import { CreateAlertForm } from '../components/CreateAlertForm'
import { HelpTip } from '../components/HelpTip'
import { useAlerts, useDeleteAlert, useUpdateAlert } from '../hooks/alerts'
import { useQuotes } from '../hooks/market'
import { describeAlert, distance } from '../lib/alerts'
import { formatPrice, formatRelative } from '../lib/format'

/** Create and manage price alerts. */
export function AlertsPage() {
  const alerts = useAlerts()
  const update = useUpdateAlert()
  const remove = useDeleteAlert()
  const all = alerts.data ?? []
  const active = all.filter((a) => a.active)
  const fired = all.filter((a) => !a.active)
  const quotes = useQuotes([...new Set(active.map((a) => a.symbol))])
  const priceOf = (symbol: string) => quotes.data?.find((q) => q.symbol === symbol)?.price

  function firedText(a: Alert): string {
    if (!a.triggered_at || a.trigger_value == null) return 'Switched off'
    const value =
      a.condition === 'day_move'
        ? Number(a.trigger_value).toFixed(2) + '%'
        : formatPrice(Number(a.trigger_value))
    return 'Fired at ' + value + ' · ' + formatRelative(new Date(a.triggered_at))
  }

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">
        <h1 className="flex items-center gap-1 text-3xl font-medium">
          Alerts <HelpTip term="price_alert" />
        </h1>
        <p className="mt-1 text-sm text-secondary">
          Checked every minute while the market is open. Fired alerts appear under the bell
        </p>

        <section aria-labelledby="active-alerts" className="mt-8">
          <h2 id="active-alerts" className="text-xl font-medium">
            Active
          </h2>
          {active.length === 0 ? (
            <p className="mt-3 text-sm text-secondary">
              No active alerts. Create one here or from any stock page
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-hairline">
              {active.map((a) => {
                const price = priceOf(a.symbol)
                const gap = price == null ? null : distance(a, price)
                return (
                  <li key={a.id} className="flex min-h-14 items-center justify-between gap-4 py-2">
                    <span>
                      <Link to={'/stocks/' + a.symbol} className="font-medium hover:underline">
                        {a.symbol}
                      </Link>{' '}
                      <span className="text-sm text-secondary">{describeAlert(a)}</span>
                      <span className="block font-mono text-xs text-muted">
                        {price == null ? '' : 'Now ' + formatPrice(price)}
                        {gap ? ' · ' + gap : ''}
                      </span>
                    </span>
                    <span className="flex shrink-0 gap-1">
                      <button
                        type="button"
                        onClick={() => update.mutate({ id: a.id, active: false })}
                        className="h-8 rounded-lg px-3 text-sm text-secondary hover:bg-raised hover:text-text"
                      >
                        Pause
                      </button>
                      <button
                        type="button"
                        aria-label={'Delete alert for ' + a.symbol}
                        onClick={() => remove.mutate(a.id)}
                        className="h-8 rounded-lg px-3 text-sm text-secondary hover:bg-raised hover:text-down"
                      >
                        Delete
                      </button>
                    </span>
                  </li>
                )
              })}
            </ul>
          )}
        </section>

        {fired.length > 0 && (
          <section aria-labelledby="fired-alerts" className="mt-10">
            <h2 id="fired-alerts" className="text-xl font-medium">
              Fired and paused
            </h2>
            <ul className="mt-3 divide-y divide-hairline">
              {fired.map((a) => (
                <li key={a.id} className="flex min-h-14 items-center justify-between gap-4 py-2">
                  <span>
                    <span className="font-medium">{a.symbol}</span>{' '}
                    <span className="text-sm text-secondary">{describeAlert(a)}</span>
                    <span className="block font-mono text-xs text-muted">{firedText(a)}</span>
                  </span>
                  <span className="flex shrink-0 gap-1">
                    <button
                      type="button"
                      onClick={() => update.mutate({ id: a.id, active: true })}
                      className="h-8 rounded-lg border border-hairline px-3 text-sm hover:bg-raised"
                    >
                      Re-arm
                    </button>
                    <button
                      type="button"
                      aria-label={'Delete alert for ' + a.symbol}
                      onClick={() => remove.mutate(a.id)}
                      className="h-8 rounded-lg px-3 text-sm text-secondary hover:bg-raised hover:text-down"
                    >
                      Delete
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>

      <aside className="lg:sticky lg:top-24 lg:self-start">
        <section
          aria-labelledby="new-alert"
          className="rounded-2xl border border-hairline bg-card px-5 py-4"
        >
          <h2 id="new-alert" className="mb-3 text-[15px] font-medium">
            New alert
          </h2>
          <CreateAlertForm />
        </section>
      </aside>
    </div>
  )
}
