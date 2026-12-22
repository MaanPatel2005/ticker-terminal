import { useState } from 'react'

import type { EconKey, EconSeries } from '../api/overview'
import { EconChart } from '../components/EconChart'
import { HelpTip } from '../components/HelpTip'
import { Segmented } from '../components/Segmented'
import { YieldCurveChart } from '../components/YieldCurveChart'
import type { GlossaryTerm } from '../help/glossary'
import { useEconOverview, useEconSeries, useYieldCurves } from '../hooks/overview'
import { formatDate } from '../lib/format'

const TERM: Record<EconKey, GlossaryTerm> = {
  fed_funds: 'fed_funds',
  cpi: 'cpi',
  unemployment: 'unemployment',
  gdp: 'gdp',
  treasury_10y: 'treasury_10y',
  spread_10y2y: 'yield_spread',
}

const SOURCE: Record<string, string> = { 'fred-api': 'FRED API', 'fred-csv': 'FRED' }

function formatValue(value: number, units: string): string {
  return units === '%'
    ? `${value.toFixed(2)}%`
    : `${value >= 0 ? '+' : '−'}${Math.abs(value).toFixed(2)} pts`
}

function formatChange(s: EconSeries): string | null {
  if (!s.latest || !s.previous) return null
  const diff = s.latest.value - s.previous.value
  const sign = diff > 0 ? '+' : diff < 0 ? '−' : ''
  const monthly = s.frequency !== 'Daily'
  return `${sign}${Math.abs(diff).toFixed(2)} pts vs ${formatDate(s.previous.date, monthly)}`
}

/** The yield curve plus key economic indicators, each with its history. */
export function EconomyPage() {
  const curves = useYieldCurves()
  const overview = useEconOverview()
  const [selected, setSelected] = useState<EconKey>('fed_funds')
  const [years, setYears] = useState<'5' | '10' | '30'>('10')
  const history = useEconSeries(selected, Number(years))
  const spread = overview.data?.find((s) => s.id === 'spread_10y2y')?.latest

  return (
    <div>
      <h1 className="text-3xl font-medium">Economy</h1>

      <section aria-labelledby="yield-curve" className="mt-8">
        <h2 id="yield-curve" className="flex items-center gap-1 text-xl font-medium">
          Treasury yield curve <HelpTip term="yield_curve" />
        </h2>
        {spread && (
          <p className="mt-1 text-sm text-secondary">
            10-year minus 2-year spread{' '}
            <span className={spread.value < 0 ? 'text-down' : 'text-text'}>
              {formatValue(spread.value, 'pts')}
            </span>
            {spread.value < 0 ? ', inverted' : ', not inverted'}
          </p>
        )}
        <div className="mt-4 max-w-4xl">
          {curves.data ? (
            <YieldCurveChart data={curves.data} />
          ) : (
            <p className="py-4 text-sm text-muted">
              {curves.isError ? 'Treasury yields are unavailable right now' : 'Loading yields'}
            </p>
          )}
        </div>
      </section>

      <section aria-labelledby="indicators" className="mt-12">
        <h2 id="indicators" className="text-xl font-medium">
          Indicators
        </h2>
        {overview.data ? (
          <ul className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
            {overview.data.map((s) => {
              const active = s.id === selected
              const change = formatChange(s)
              return (
                <li key={s.id}>
                  <button
                    type="button"
                    aria-pressed={active}
                    onClick={() => setSelected(s.id)}
                    className={`h-full w-full rounded-2xl border px-4 py-4 text-left transition-colors duration-150 ease-soft ${
                      active
                        ? 'border-hairline-strong bg-raised'
                        : 'border-hairline bg-card hover:bg-raised'
                    }`}
                  >
                    <span className="block text-sm text-secondary">{s.title}</span>
                    <span className="num mt-2 block text-2xl font-medium">
                      {s.latest ? formatValue(s.latest.value, s.units) : '—'}
                    </span>
                    {change && <span className="num mt-1 block text-xs text-muted">{change}</span>}
                  </button>
                </li>
              )
            })}
          </ul>
        ) : (
          <p className="mt-4 text-sm text-muted">
            {overview.isError ? 'Economic data is unavailable right now' : 'Loading indicators'}
          </p>
        )}
      </section>

      {history.data && (
        <section aria-labelledby="history" className="mt-10">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="history" className="flex items-center gap-1 text-xl font-medium">
              {history.data.title} <HelpTip term={TERM[selected]} />
            </h2>
            <Segmented
              label="History length"
              value={years}
              onChange={setYears}
              options={[
                { value: '5', label: '5Y' },
                { value: '10', label: '10Y' },
                { value: '30', label: '30Y' },
              ]}
            />
          </div>
          <div className="mt-4">
            <EconChart
              points={history.data.points}
              units={history.data.units}
              zeroLine={selected === 'gdp' || selected === 'spread_10y2y'}
            />
          </div>
          <p className="mt-3 font-mono text-xs text-muted">
            {history.data.frequency} · Source: {SOURCE[history.data.source] ?? history.data.source}
            {history.data.latest &&
              ` · latest ${formatDate(history.data.latest.date, history.data.frequency !== 'Daily')}`}
          </p>
        </section>
      )}
    </div>
  )
}
