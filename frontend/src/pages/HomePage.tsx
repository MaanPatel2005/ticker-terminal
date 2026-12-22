import { HelpTip } from '../components/HelpTip'
import { NewsList } from '../components/NewsList'
import { AccountCard } from '../components/AccountCard'
import { QuoteList } from '../components/QuoteList'
import { QuotePanel } from '../components/QuotePanel'
import { useNews } from '../hooks/company'
import { useWatchlists } from '../hooks/trading'
import { useQuotes } from '../hooks/market'

const POPULAR = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'QQQ']

const SECTORS: Record<string, string> = {
  XLK: 'Technology',
  XLF: 'Financials',
  XLV: 'Health care',
  XLY: 'Consumer discretionary',
  XLP: 'Consumer staples',
  XLE: 'Energy',
  XLI: 'Industrials',
  XLB: 'Materials',
  XLU: 'Utilities',
  XLRE: 'Real estate',
  XLC: 'Communication services',
}

/** Market snapshot: the S&P 500 chart, sector moves, market news, and popular tickers. */
export function HomePage() {
  const popular = useQuotes(POPULAR)
  const sectors = useQuotes(Object.keys(SECTORS))
  const news = useNews(null, 8)
  const watchlists = useWatchlists()
  const firstList = watchlists.data?.[0]
  const watched = useQuotes(firstList?.symbols ?? [])
  const sortedSectors = [...(sectors.data ?? [])].sort(
    (a, b) => b.change_percent - a.change_percent,
  )

  return (
    <div className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0">
        <QuotePanel
          symbol="SPY"
          heading={
            <span className="inline-flex items-center gap-1">
              S&amp;P 500 · SPY <HelpTip term="etf" />
            </span>
          }
        />

        <section aria-labelledby="sectors" className="mt-12">
          <h2 id="sectors" className="flex items-center gap-1 text-xl font-medium">
            Sectors today <HelpTip term="sector" />
          </h2>
          <p className="mt-1 text-sm text-secondary">
            The 11 S&amp;P 500 sectors, tracked by their SPDR sector ETFs, ranked by change since
            the previous close
          </p>
          <div className="mt-4">
            {sortedSectors.length ? (
              <QuoteList quotes={sortedSectors} labels={SECTORS} showBars />
            ) : (
              <ListPlaceholder rows={11} failed={sectors.isError || sectors.isSuccess} />
            )}
          </div>
        </section>

        <section aria-labelledby="market-news" className="mt-12">
          <h2 id="market-news" className="text-xl font-medium">
            Market news
          </h2>
          <div className="mt-2">
            <NewsList items={news.data} isError={news.isError} isPending={news.isPending} />
          </div>
        </section>
      </div>

      <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
        <AccountCard />
        {firstList && firstList.symbols.length > 0 && (
          <section
            aria-labelledby="home-watchlist"
            className="rounded-2xl border border-hairline bg-card px-5 py-4"
          >
            <h2 id="home-watchlist" className="text-[15px] font-medium">
              {firstList.name}
            </h2>
            <div className="mt-2">
              {watched.data?.length ? (
                <QuoteList quotes={watched.data} />
              ) : (
                <ListPlaceholder rows={firstList.symbols.length} failed={watched.isError} />
              )}
            </div>
          </section>
        )}
        <section
          aria-labelledby="popular"
          className="rounded-2xl border border-hairline bg-card px-5 py-4"
        >
          <h2 id="popular" className="text-[15px] font-medium">
            Popular
          </h2>
          <div className="mt-2">
            {popular.data?.length ? (
              <QuoteList quotes={popular.data} />
            ) : (
              <ListPlaceholder
                rows={POPULAR.length}
                failed={popular.isError || popular.isSuccess}
              />
            )}
          </div>
        </section>
      </aside>
    </div>
  )
}

/** Loading rows, or a message once the request has finished without quotes. */
function ListPlaceholder({ rows, failed }: { rows: number; failed: boolean }) {
  if (failed) return <p className="py-4 text-sm text-muted">Quotes are unavailable right now</p>
  return (
    <ul aria-label="Loading quotes" className="divide-y divide-hairline">
      {Array.from({ length: rows }, (_, i) => (
        <li key={i} className="flex h-14 items-center">
          <span className="h-3 w-32 rounded bg-raised" />
        </li>
      ))}
    </ul>
  )
}
