import { useParams } from 'react-router'

import { HelpTip } from '../components/HelpTip'
import { QuotePanel } from '../components/QuotePanel'
import type { GlossaryTerm } from '../help/glossary'
import { useQuote } from '../hooks/market'
import { formatCompact, formatPrice } from '../lib/format'

/** One stock or ETF: price, chart with indicators, and key stats. */
export function SecurityPage() {
  const symbol = (useParams().symbol ?? '').toUpperCase()
  const quote = useQuote(symbol)
  const q = quote.data

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">
        <QuotePanel
          key={symbol}
          symbol={symbol}
          showControls
          heading={
            q ? (
              <h1 className="text-sm text-secondary">
                <span className="font-medium text-text">{q.name ?? symbol}</span> · {symbol}
              </h1>
            ) : (
              <h1 className="sr-only">{symbol}</h1>
            )
          }
        />
      </div>

      {q && (
        <aside className="lg:sticky lg:top-24 lg:self-start">
          <section
            aria-labelledby="key-stats"
            className="rounded-2xl border border-hairline bg-card px-5 py-4"
          >
            <h2 id="key-stats" className="text-[15px] font-medium">
              Key stats
            </h2>
            <dl className="mt-2 divide-y divide-hairline">
              <Stat label="Open" term="open" value={formatPrice(q.open)} />
              <Stat
                label="Previous close"
                term="previous_close"
                value={formatPrice(q.previous_close)}
              />
              <Stat
                label="Day’s range"
                term="day_range"
                value={`${formatPrice(q.day_low)} – ${formatPrice(q.day_high)}`}
              />
              <Stat
                label="52-week range"
                term="week52_range"
                value={`${formatPrice(q.year_low)} – ${formatPrice(q.year_high)}`}
              />
              <Stat label="Volume" term="volume" value={formatCompact(q.volume)} />
              <Stat
                label="Market cap"
                term="market_cap"
                value={formatCompact(q.market_cap, { dollars: true })}
              />
            </dl>
            <p className="mt-3 font-mono text-xs text-muted">Source: {q.source}</p>
          </section>
        </aside>
      )}
    </div>
  )
}

function Stat({ label, term, value }: { label: string; term: GlossaryTerm; value: string }) {
  return (
    <div className="flex h-11 items-center justify-between gap-4">
      <dt className="flex items-center gap-1 text-sm text-secondary">
        {label} <HelpTip term={term} align="right" />
      </dt>
      <dd className="num text-right text-sm">{value}</dd>
    </div>
  )
}
