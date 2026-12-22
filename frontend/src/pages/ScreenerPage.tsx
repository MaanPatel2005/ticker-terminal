import { X } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router'

import type { ScreenerField, ScreenerFilters, ScreenerRow, SortField } from '../api/screener'
import { HelpTip } from '../components/HelpTip'
import {
  useDeleteSavedScreen,
  useRefreshScreener,
  useSavedScreens,
  useSaveScreen,
  useScreener,
  useScreenerSectors,
  useScreenerStatus,
} from '../hooks/screener'
import { useDebounced } from '../hooks/useDebounced'
import {
  formatCompact,
  formatNumber,
  formatPercent,
  formatPrice,
  formatStamp,
  trendClass,
} from '../lib/format'
import { activeFilterCount, EMPTY_FILTERS, FIELDS, PRESETS } from '../lib/screener'

type Inputs = Partial<Record<ScreenerField, { min: string; max: string }>>

const PAGE = 50

/** Text for the min/max boxes from filter values (in the units people type). */
function toInputs(filters: ScreenerFilters): Inputs {
  const inputs: Inputs = {}
  for (const spec of FIELDS) {
    const range = filters.ranges[spec.field]
    if (!range) continue
    const show = (v: number | null | undefined) =>
      v == null ? '' : String(+(v / spec.scale).toFixed(4))
    inputs[spec.field] = { min: show(range.min), max: show(range.max) }
  }
  return inputs
}

interface Column {
  key: SortField
  label: string
  render: (row: ScreenerRow) => React.ReactNode
  numeric?: boolean
}

const pctCell = (v: number | null) =>
  v == null ? '—' : <span className={trendClass(v)}>{formatPercent(v)}</span>

const COLUMNS: Column[] = [
  {
    key: 'sector',
    label: 'Sector',
    render: (r) => <span className="text-secondary">{r.sector}</span>,
  },
  { key: 'price', label: 'Price', numeric: true, render: (r) => formatPrice(r.price) },
  {
    key: 'market_cap',
    label: 'Market cap',
    numeric: true,
    render: (r) => formatCompact(r.market_cap, { dollars: true }),
  },
  {
    key: 'pe_ratio',
    label: 'P/E',
    numeric: true,
    render: (r) => (r.pe_ratio == null ? '—' : formatNumber(r.pe_ratio, 1)),
  },
  {
    key: 'dividend_yield',
    label: 'Yield',
    numeric: true,
    render: (r) => (r.dividend_yield == null ? '—' : r.dividend_yield.toFixed(2) + '%'),
  },
  { key: 'change_1d', label: 'Today', numeric: true, render: (r) => pctCell(r.change_1d) },
  { key: 'change_ytd', label: 'YTD', numeric: true, render: (r) => pctCell(r.change_ytd) },
  {
    key: 'from_high',
    label: 'From high',
    numeric: true,
    render: (r) => (r.from_high == null ? '—' : formatPercent(r.from_high)),
  },
]

/** Filter all S&P 500 stocks by fundamentals and price performance. */
export function ScreenerPage() {
  const status = useScreenerStatus()
  const refresh = useRefreshScreener()
  const saved = useSavedScreens()
  const saveScreen = useSaveScreen()
  const deleteScreen = useDeleteSavedScreen()

  const [filters, setFilters] = useState<ScreenerFilters>(EMPTY_FILTERS)
  const [inputs, setInputs] = useState<Inputs>({})
  const [sort, setSort] = useState<SortField>('market_cap')
  const [descending, setDescending] = useState(true)
  const [limit, setLimit] = useState(PAGE)
  const [saveName, setSaveName] = useState('')

  const dataVersion = status.data?.as_of ?? null
  const query = useDebounced({ ...filters, sort, descending, limit }, 250)
  const result = useScreener(query, dataVersion)
  const sectors = useScreenerSectors(dataVersion != null)

  function apply(next: ScreenerFilters) {
    setFilters(next)
    setInputs(toInputs(next))
    setLimit(PAGE)
  }

  function setBound(field: ScreenerField, bound: 'min' | 'max', text: string, scale: number) {
    const clean = text.replace(/[^0-9.-]/g, '')
    const current = inputs[field] ?? { min: '', max: '' }
    setInputs({ ...inputs, [field]: { ...current, [bound]: clean } })
    const value =
      clean === '' || clean === '-' || Number.isNaN(Number(clean)) ? null : Number(clean) * scale
    const range = { ...filters.ranges[field], [bound]: value }
    setFilters({ ...filters, ranges: { ...filters.ranges, [field]: range } })
    setLimit(PAGE)
  }

  function toggleSector(sector: string) {
    const has = filters.sectors.includes(sector)
    setFilters({
      ...filters,
      sectors: has ? filters.sectors.filter((s) => s !== sector) : [...filters.sectors, sector],
    })
    setLimit(PAGE)
  }

  function sortBy(key: SortField) {
    if (key === sort) setDescending(!descending)
    else {
      setSort(key)
      setDescending(key !== 'symbol' && key !== 'sector')
    }
  }

  const s = status.data
  const noData = s != null && s.count === 0
  const active = activeFilterCount(filters)

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-1 text-3xl font-medium">
            Screener <HelpTip term="screener" />
          </h1>
          <p
            className="mt-1 font-mono text-xs text-muted"
            role="status"
            aria-label="Screener status"
          >
            {s == null
              ? 'Loading'
              : noData
                ? s.building
                  ? 'Building screener data for 503 stocks. This takes about a minute'
                  : 'No screener data yet'
                : 'S&P 500 · ' +
                  s.count +
                  ' stocks · prices from the last close · updated ' +
                  formatStamp(new Date(s.as_of ?? '')) +
                  (s.building ? ' · updating' : '')}
          </p>
          {s?.last_error && !s.building && (
            <p className="mt-1 text-xs text-warn">
              The last update failed ({s.last_error}). It retries automatically every hour
            </p>
          )}
        </div>
        <button
          type="button"
          disabled={s?.building || refresh.isPending}
          onClick={() => refresh.mutate()}
          className="h-9 rounded-lg border border-hairline px-4 text-sm transition-colors duration-150 ease-soft hover:bg-raised disabled:opacity-50"
        >
          {s?.building ? 'Updating' : 'Refresh data'}
        </button>
      </div>

      {/* Presets */}
      <section aria-label="Strategies" className="mt-6 flex flex-wrap items-center gap-2">
        <span className="text-sm text-secondary">Start from</span>
        {PRESETS.map((p) => (
          <span key={p.id} className="inline-flex items-center gap-0.5">
            <button
              type="button"
              onClick={() => apply(p.filters)}
              className="h-8 rounded-lg border border-hairline px-3 text-sm transition-colors duration-150 ease-soft hover:bg-raised"
            >
              {p.label}
            </button>
            <HelpTip term={p.term} />
          </span>
        ))}
      </section>

      {/* Filters */}
      <section aria-label="Filters" className="mt-6 rounded-2xl border border-hairline bg-card p-5">
        {sectors.data && sectors.data.length > 0 && (
          <div role="group" aria-label="Sectors" className="flex flex-wrap gap-1.5">
            {sectors.data.map((sector) => {
              const on = filters.sectors.includes(sector)
              return (
                <button
                  key={sector}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggleSector(sector)}
                  className={
                    'h-7 rounded-md px-2.5 text-xs transition-colors duration-150 ease-soft ' +
                    (on ? 'bg-text text-page' : 'bg-raised text-secondary hover:text-text')
                  }
                >
                  {sector}
                </button>
              )
            })}
          </div>
        )}
        <div className="mt-4 grid gap-x-6 gap-y-3 sm:grid-cols-2 xl:grid-cols-3">
          {FIELDS.map((spec) => {
            const value = inputs[spec.field] ?? { min: '', max: '' }
            const box =
              'num h-8 w-20 rounded-md border border-hairline bg-raised px-2 text-right text-sm focus:border-hairline-strong focus:bg-card focus:outline-none'
            return (
              <div key={spec.field} className="flex items-center justify-between gap-2">
                <span className="flex items-center gap-1 text-sm text-secondary">
                  {spec.label}
                  {spec.unit && <span className="font-mono text-xs text-muted">{spec.unit}</span>}
                  {spec.term && <HelpTip term={spec.term} />}
                </span>
                <span className="flex items-center gap-1">
                  <input
                    aria-label={spec.label + ' minimum'}
                    placeholder="min"
                    inputMode="decimal"
                    value={value.min}
                    onChange={(e) => setBound(spec.field, 'min', e.target.value, spec.scale)}
                    className={box}
                  />
                  <span className="text-muted">–</span>
                  <input
                    aria-label={spec.label + ' maximum'}
                    placeholder="max"
                    inputMode="decimal"
                    value={value.max}
                    onChange={(e) => setBound(spec.field, 'max', e.target.value, spec.scale)}
                    className={box}
                  />
                </span>
              </div>
            )
          })}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-hairline pt-4">
          <button
            type="button"
            disabled={active === 0}
            onClick={() => apply(EMPTY_FILTERS)}
            className="h-8 rounded-lg px-3 text-sm text-secondary hover:bg-raised hover:text-text disabled:opacity-40"
          >
            Clear filters{active ? ' (' + active + ')' : ''}
          </button>
          <form
            className="ml-auto flex items-center gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (!saveName.trim()) return
              saveScreen.mutate(
                { name: saveName.trim(), filters },
                { onSuccess: () => setSaveName('') },
              )
            }}
          >
            <input
              aria-label="Screen name"
              placeholder="Name this screen"
              maxLength={60}
              value={saveName}
              onChange={(e) => setSaveName(e.target.value)}
              className="h-8 w-44 rounded-md border border-hairline bg-raised px-2 text-sm placeholder:text-muted focus:border-hairline-strong focus:bg-card focus:outline-none"
            />
            <button
              type="submit"
              disabled={!saveName.trim()}
              className="h-8 rounded-lg bg-text px-3 text-sm font-medium text-page disabled:opacity-40"
            >
              Save
            </button>
          </form>
        </div>
        {saved.data && saved.data.length > 0 && (
          <ul aria-label="Saved screens" className="mt-3 flex flex-wrap gap-1.5">
            {saved.data.map((screen) => (
              <li
                key={screen.id}
                className="inline-flex items-center rounded-md border border-hairline text-sm"
              >
                <button
                  type="button"
                  onClick={() => apply(screen.filters)}
                  className="h-7 rounded-l-md px-2.5 hover:bg-raised"
                >
                  {screen.name}
                </button>
                <button
                  type="button"
                  aria-label={'Delete saved screen ' + screen.name}
                  onClick={() => deleteScreen.mutate(screen.id)}
                  className="grid h-7 w-7 place-items-center rounded-r-md text-muted hover:bg-raised hover:text-text"
                >
                  <X size={14} strokeWidth={1.5} aria-hidden />
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Results */}
      <section aria-label="Results" className="mt-6">
        {noData ? (
          <div className="rounded-xl border border-dashed border-hairline-strong px-4 py-8 text-center text-sm text-secondary">
            {s?.building ? (
              'Building screener data for 503 stocks. Results appear here when it finishes'
            ) : (
              <button
                type="button"
                onClick={() => refresh.mutate()}
                className="underline decoration-hairline-strong underline-offset-4"
              >
                Build screener data now
              </button>
            )}
          </div>
        ) : result.data ? (
          <>
            <p className="text-sm text-secondary">
              <span className="num text-text">{result.data.total}</span> of {s?.count ?? 0} stocks
              match
            </p>
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[860px] text-sm">
                <thead>
                  <tr className="h-10 border-b border-hairline text-secondary">
                    <SortHeader
                      label="Symbol"
                      column="symbol"
                      sort={sort}
                      descending={descending}
                      onSort={sortBy}
                    />
                    {COLUMNS.map((c) => (
                      <SortHeader
                        key={c.key}
                        label={c.label}
                        column={c.key}
                        numeric={c.numeric}
                        sort={sort}
                        descending={descending}
                        onSort={sortBy}
                      />
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {result.data.rows.map((row) => (
                    <tr key={row.symbol} className="h-12">
                      <td>
                        <Link to={'/stocks/' + row.symbol} className="block hover:underline">
                          <span className="block font-medium">{row.symbol}</span>
                          <span className="block max-w-56 truncate text-xs text-secondary">
                            {row.name}
                          </span>
                        </Link>
                      </td>
                      {COLUMNS.map((c) => (
                        <td key={c.key} className={c.numeric ? 'num text-right' : 'pr-4'}>
                          {c.render(row)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {result.data.rows.length < result.data.total && (
              <button
                type="button"
                onClick={() => setLimit(limit + PAGE)}
                className="mt-4 h-9 rounded-lg border border-hairline px-4 text-sm hover:bg-raised"
              >
                Show more
              </button>
            )}
          </>
        ) : (
          <p className="text-sm text-muted">
            {result.isError ? 'The screener is unavailable right now' : 'Loading'}
          </p>
        )}
      </section>
    </div>
  )
}

function SortHeader(props: {
  label: string
  column: SortField
  sort: SortField
  descending: boolean
  numeric?: boolean
  onSort: (column: SortField) => void
}) {
  const active = props.sort === props.column
  const direction = active ? (props.descending ? 'descending' : 'ascending') : 'none'
  return (
    <th
      scope="col"
      aria-sort={direction}
      className={'font-normal ' + (props.numeric ? 'text-right' : 'text-left')}
    >
      <button
        type="button"
        onClick={() => props.onSort(props.column)}
        className={
          'inline-flex h-8 items-center gap-1 rounded hover:text-text ' +
          (active ? 'text-text' : '')
        }
      >
        {props.label}
        <span aria-hidden className="font-mono text-[10px]">
          {active ? (props.descending ? '▼' : '▲') : ''}
        </span>
      </button>
    </th>
  )
}
