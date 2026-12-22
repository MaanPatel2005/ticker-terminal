import { useState } from 'react'
import { Link } from 'react-router'

import type { SectorPeriod } from '../api/overview'
import { HeatMap } from '../components/HeatMap'
import { HelpTip } from '../components/HelpTip'
import { MoversList } from '../components/MoversList'
import { SectorBars } from '../components/SectorBars'
import { Segmented } from '../components/Segmented'
import { Stamp } from '../components/Stamp'
import type { GlossaryTerm } from '../help/glossary'
import { useIndices, useSectors, useSnapshot } from '../hooks/overview'
import { formatDate, formatNumber, formatPercent, trendClass } from '../lib/format'

/** ETF that tracks each index, so a card can open a chartable page. */
const INDEX_ETF: Record<string, string> = {
  '^GSPC': 'SPY',
  '^IXIC': 'QQQ',
  '^DJI': 'DIA',
  '^RUT': 'IWM',
}

type MoverTab = 'gainers' | 'losers' | 'most_active'

/** Market overview: indices, breadth, movers, sector returns, and the heat map. */
export function MarketPage() {
  const indices = useIndices()
  const sectors = useSectors()
  const snapshot = useSnapshot()
  const [moverTab, setMoverTab] = useState<MoverTab>('gainers')
  const [period, setPeriod] = useState<SectorPeriod>('1D')
  const snap = snapshot.data

  return (
    <div>
      <h1 className="text-3xl font-medium">Market</h1>

      {/* Indices */}
      <section aria-label="Indices" className="mt-6">
        {indices.data ? (
          <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
            {indices.data.map((q) => {
              const etf = INDEX_ETF[q.symbol]
              const body = (
                <>
                  <span className="flex items-center gap-1 text-sm text-secondary">
                    {q.name}
                    <HelpTip term={(q.symbol === '^VIX' ? 'vix' : 'index') as GlossaryTerm} />
                  </span>
                  <span className="num mt-2 block text-2xl font-medium">
                    {formatNumber(q.price)}
                  </span>
                  <span className={`num mt-1 block text-sm ${trendClass(q.change)}`}>
                    {formatPercent(q.change_percent)} today
                  </span>
                </>
              )
              return (
                <li key={q.symbol} className="rounded-2xl border border-hairline bg-card px-5 py-4">
                  {etf ? (
                    <div>
                      {body}
                      <Link
                        to={`/stocks/${etf}`}
                        className="mt-2 inline-block font-mono text-xs text-muted underline decoration-hairline-strong underline-offset-4 hover:text-text"
                      >
                        Chart via {etf}
                      </Link>
                    </div>
                  ) : (
                    body
                  )}
                </li>
              )
            })}
          </ul>
        ) : (
          <p className="text-sm text-muted">
            {indices.isError ? 'Index quotes are unavailable right now' : 'Loading indices'}
          </p>
        )}
        {indices.data?.[0] && (
          <p className="mt-2">
            <Stamp asOf={indices.data[0].as_of} />
          </p>
        )}
      </section>

      <div className="mt-12 grid gap-12 lg:grid-cols-2">
        {/* Movers and breadth */}
        <section aria-labelledby="movers">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="movers" className="flex items-center gap-1 text-xl font-medium">
              S&amp;P 500 movers <HelpTip term="movers" />
            </h2>
            <Segmented
              label="Movers list"
              value={moverTab}
              onChange={setMoverTab}
              options={[
                { value: 'gainers', label: 'Gainers' },
                { value: 'losers', label: 'Losers' },
                { value: 'most_active', label: 'Most active' },
              ]}
            />
          </div>
          {snap ? (
            <>
              <Breadth {...snap.breadth} />
              <div className="mt-2">
                <MoversList moves={snap[moverTab]} showVolume={moverTab === 'most_active'} />
              </div>
              <p className="mt-3 font-mono text-xs text-muted">
                Session of {formatDate(snap.session_date)}
                {snap.refreshing ? ' · updating' : ''}
              </p>
            </>
          ) : (
            <SnapshotWaiting failed={snapshot.isError} />
          )}
        </section>

        {/* Sectors */}
        <section aria-labelledby="sector-returns">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="sector-returns" className="flex items-center gap-1 text-xl font-medium">
              Sectors <HelpTip term="sector_returns" />
            </h2>
            <Segmented
              label="Sector period"
              value={period}
              onChange={setPeriod}
              options={[
                { value: '1D', label: '1D' },
                { value: '1W', label: '1W' },
                { value: '1M', label: '1M' },
                { value: 'YTD', label: 'YTD' },
              ]}
            />
          </div>
          <div className="mt-4">
            {sectors.data ? (
              <SectorBars sectors={sectors.data} period={period} />
            ) : (
              <p className="py-4 text-sm text-muted">
                {sectors.isError ? 'Sector data is unavailable right now' : 'Loading sectors'}
              </p>
            )}
          </div>
        </section>
      </div>

      {/* Heat map */}
      <section aria-labelledby="heat-map" className="mt-12">
        <h2 id="heat-map" className="flex items-center gap-1 text-xl font-medium">
          S&amp;P 500 heat map <HelpTip term="heat_map" />
        </h2>
        <p className="mt-1 text-sm text-secondary">
          Each tile is one stock, grouped by sector and colored by today’s change
        </p>
        <div className="mt-4">
          {snap ? <HeatMap stocks={snap.stocks} /> : <SnapshotWaiting failed={snapshot.isError} />}
        </div>
      </section>
    </div>
  )
}

function Breadth({
  advancers,
  decliners,
  unchanged,
}: {
  advancers: number
  decliners: number
  unchanged: number
}) {
  const total = Math.max(1, advancers + decliners + unchanged)
  return (
    <div className="mt-4" aria-label="Market breadth">
      <div className="flex items-center justify-between text-sm">
        <span className="text-up">{advancers} advancing</span>
        <span className="flex items-center gap-1 text-secondary">
          Breadth <HelpTip term="breadth" />
        </span>
        <span className="text-down">{decliners} declining</span>
      </div>
      <div className="mt-2 flex h-1.5 overflow-hidden rounded-full bg-raised">
        <span className="bg-up" style={{ width: `${(advancers / total) * 100}%` }} />
        <span className="flex-1" />
        <span className="bg-down" style={{ width: `${(decliners / total) * 100}%` }} />
      </div>
    </div>
  )
}

function SnapshotWaiting({ failed }: { failed: boolean }) {
  return (
    <p className="py-4 text-sm text-muted">
      {failed
        ? 'The S&P 500 snapshot is unavailable right now'
        : 'Building the S&P 500 snapshot from 503 stocks. The first load takes about 15 seconds'}
    </p>
  )
}
