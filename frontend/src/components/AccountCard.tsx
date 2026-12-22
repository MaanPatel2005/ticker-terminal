import { Link } from 'react-router'

import { usePortfolio } from '../hooks/trading'
import { formatPercent, formatPrice, formatSignedPrice, num, trendClass } from '../lib/format'

/** Compact paper-account summary for the Home page. */
export function AccountCard() {
  const { data } = usePortfolio()
  if (!data) return null
  const today = num(data.day_change) ?? 0
  const total = num(data.total_return_percent) ?? 0

  return (
    <section
      aria-labelledby="account-card"
      className="rounded-2xl border border-hairline bg-card px-5 py-4"
    >
      <h2 id="account-card" className="text-[15px] font-medium">
        Paper account
      </h2>
      <p className="num mt-2 text-2xl font-medium">{formatPrice(num(data.equity))}</p>
      <p className="num mt-1 text-sm">
        <span className={trendClass(today)}>{formatSignedPrice(today)}</span>
        <span className="text-secondary"> today · </span>
        <span className={trendClass(total)}>{formatPercent(total)}</span>
        <span className="text-secondary"> since start</span>
      </p>
      <Link
        to="/portfolio"
        className="mt-3 inline-block font-mono text-xs text-muted underline decoration-hairline-strong underline-offset-4 hover:text-text"
      >
        View portfolio
      </Link>
    </section>
  )
}
