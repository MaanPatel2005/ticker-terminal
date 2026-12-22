import { TrendingUp } from 'lucide-react'
import { Link, useParams } from 'react-router'

import { AboutSection } from '../components/AboutSection'
import { AlertMenu } from '../components/AlertMenu'
import { FinancialsSection } from '../components/FinancialsSection'
import { HelpTip } from '../components/HelpTip'
import { NewsList } from '../components/NewsList'
import { QuotePanel } from '../components/QuotePanel'
import { TradePanel } from '../components/TradePanel'
import { WatchlistMenu } from '../components/WatchlistMenu'
import type { GlossaryTerm } from '../help/glossary'
import { useNews, useProfile } from '../hooks/company'
import { useQuote } from '../hooks/market'
import { formatCompact, formatNumber, formatPercentValue, formatPrice } from '../lib/format'

/** One stock or ETF: price and chart, about, financials, news, and key stats. */
export function SecurityPage() {
  const symbol = (useParams().symbol ?? '').toUpperCase()
  const quote = useQuote(symbol)
  const profile = useProfile(symbol)
  const news = useNews(quote.data ? symbol : null, 8)
  const q = quote.data
  const p = profile.data
  const isEtf = p?.type === 'etf'

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">
        <QuotePanel
          key={symbol}
          symbol={symbol}
          showControls
          heading={
            q ? (
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h1 className="text-sm text-secondary">
                  <span className="font-medium text-text">{q.name ?? symbol}</span> · {symbol}
                </h1>
                <div className="flex gap-2">
                  <Link
                    to={'/forecast?symbol=' + encodeURIComponent(q.symbol)}
                    className="flex h-8 items-center gap-1.5 rounded-lg border border-hairline px-3 text-sm transition-colors duration-150 ease-soft hover:bg-raised"
                  >
                    <TrendingUp aria-hidden size={14} />
                    Forecast
                  </Link>
                  <AlertMenu symbol={q.symbol} price={q.price} />
                  <WatchlistMenu symbol={q.symbol} />
                </div>
              </div>
            ) : (
              <h1 className="sr-only">{symbol}</h1>
            )
          }
        />

        {q && (
          <>
            {p && <AboutSection profile={p} />}
            {p && !isEtf && <FinancialsSection key={symbol} symbol={symbol} />}
            <section aria-labelledby="news" className="mt-12">
              <h2 id="news" className="text-xl font-medium">
                News
              </h2>
              <div className="mt-2">
                <NewsList items={news.data} isError={news.isError} isPending={news.isPending} />
              </div>
            </section>
          </>
        )}
      </div>

      {q && (
        <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
          <TradePanel symbol={q.symbol} price={q.price} />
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
                label="Avg volume"
                term="avg_volume"
                value={formatCompact(p?.stats.avg_volume)}
              />
              <Stat
                label="Market cap"
                term="market_cap"
                value={formatCompact(q.market_cap, { dollars: true })}
              />
              <Stat label="P/E ratio" term="pe_ratio" value={formatNumber(p?.stats.pe_ratio)} />
              {!isEtf && (
                <>
                  <Stat
                    label="Forward P/E"
                    term="forward_pe"
                    value={formatNumber(p?.stats.forward_pe)}
                  />
                  <Stat label="EPS (TTM)" term="eps" value={formatPrice(p?.stats.eps)} />
                </>
              )}
              <Stat
                label="Dividend yield"
                term="dividend_yield"
                value={formatPercentValue(p?.stats.dividend_yield)}
              />
              <Stat label="Beta" term="beta" value={formatNumber(p?.stats.beta)} />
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
        {label} <HelpTip term={term} />
      </dt>
      <dd className="num text-right text-sm">{value}</dd>
    </div>
  )
}
