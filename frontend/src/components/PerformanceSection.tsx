import { usePerformance } from '../hooks/trading'
import { formatDate, formatPercent, num, trendClass } from '../lib/format'
import { HelpTip } from './HelpTip'
import { PerformanceChart } from './PerformanceChart'

/** The account's return since the start, next to SPY's over the same period. */
export function PerformanceSection() {
  const { data, isError } = usePerformance()

  if (isError) {
    return (
      <section aria-labelledby="performance" className="mt-10">
        <h2 id="performance" className="text-xl font-medium">
          Performance
        </h2>
        <p className="mt-2 text-sm text-muted">Performance is unavailable right now</p>
      </section>
    )
  }
  if (!data) return null

  const mine = num(data.account_return) ?? 0
  const spy = num(data.benchmark_return)
  const gap = spy == null ? null : mine - spy
  let verdict = ''
  if (gap != null) {
    const pts = Math.abs(gap).toFixed(2) + ' pts'
    verdict =
      gap > 0 ? 'ahead of SPY by ' + pts : gap < 0 ? 'behind SPY by ' + pts : 'even with SPY'
  }

  return (
    <section aria-labelledby="performance" className="mt-10">
      <h2 id="performance" className="flex items-center gap-1 text-xl font-medium">
        Performance <HelpTip term="benchmark" />
      </h2>
      <p className="mt-1 text-sm text-secondary">
        Since {formatDate(data.start.slice(0, 10))}, compared with the S&amp;P 500
      </p>

      <dl className="mt-4 flex flex-wrap gap-x-10 gap-y-3">
        <div>
          <dt className="flex items-center gap-2 text-sm text-secondary">
            <span aria-hidden className="h-0.5 w-4 rounded bg-accent" />
            Your account
          </dt>
          <dd className={'num mt-1 text-2xl font-medium ' + trendClass(mine)}>
            {formatPercent(mine)}
          </dd>
        </div>
        <div>
          <dt className="flex items-center gap-2 text-sm text-secondary">
            <span aria-hidden className="h-0 w-4 border-t-2 border-dashed border-muted" />
            S&amp;P 500 ({data.benchmark})
          </dt>
          <dd className={'num mt-1 text-2xl font-medium ' + trendClass(spy ?? 0)}>
            {spy == null ? '—' : formatPercent(spy)}
          </dd>
        </div>
        {verdict && (
          <div className="self-end pb-1 font-mono text-xs text-muted">You are {verdict}</div>
        )}
      </dl>

      <div className="mt-4">
        {data.points.length >= 2 ? (
          <PerformanceChart points={data.points} />
        ) : (
          <p className="rounded-xl border border-dashed border-hairline-strong px-4 py-6 text-sm text-secondary">
            The chart fills in as days pass: your account value is saved a few minutes after each
            market close.
          </p>
        )}
      </div>
    </section>
  )
}
