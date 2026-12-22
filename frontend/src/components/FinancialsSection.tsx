import { useState } from 'react'

import { ApiError } from '../api/client'
import type { PeriodKind, StatementKind } from '../api/company'
import type { GlossaryTerm } from '../help/glossary'
import { useFinancials } from '../hooks/company'
import { formatStatementValue } from '../lib/format'
import { HelpTip } from './HelpTip'
import { Segmented } from './Segmented'

const STATEMENT_TERM: Record<StatementKind, GlossaryTerm> = {
  income: 'income_statement',
  balance: 'balance_sheet',
  cashflow: 'cash_flow_statement',
}

/** Help for the rows where a definition helps most. */
const ROW_TERM: Partial<Record<string, GlossaryTerm>> = {
  revenue: 'revenue',
  gross_profit: 'gross_profit',
  operating_income: 'operating_income',
  net_income: 'net_income',
  eps_diluted: 'eps',
  shareholders_equity: 'shareholders_equity',
  capex: 'capex',
  free_cash_flow: 'free_cash_flow',
}

const SOURCE_LABEL: Record<string, string> = {
  'sec-edgar': 'SEC EDGAR filings',
  yfinance: 'Yahoo Finance',
}

/** Income statement, balance sheet, or cash flow as a table of recent periods. */
export function FinancialsSection({ symbol }: { symbol: string }) {
  const [statement, setStatement] = useState<StatementKind>('income')
  const [period, setPeriod] = useState<PeriodKind>('annual')
  const { data, isPending, isError, error } = useFinancials(symbol, statement, period)

  return (
    <section aria-labelledby="financials" className="mt-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h2 id="financials" className="flex items-center gap-1 text-xl font-medium">
          Financials <HelpTip term={STATEMENT_TERM[statement]} />
        </h2>
        <div className="flex flex-wrap gap-2">
          <Segmented
            label="Statement"
            value={statement}
            onChange={setStatement}
            options={[
              { value: 'income', label: 'Income' },
              { value: 'balance', label: 'Balance sheet' },
              { value: 'cashflow', label: 'Cash flow' },
            ]}
          />
          <Segmented
            label="Period"
            value={period}
            onChange={setPeriod}
            options={[
              { value: 'annual', label: 'Annual' },
              { value: 'quarterly', label: 'Quarterly' },
            ]}
          />
        </div>
      </div>

      {isPending ? (
        <div aria-label="Loading financials" className="mt-4 h-64 rounded-xl bg-raised" />
      ) : isError ? (
        <p className="mt-4 text-sm text-muted">
          {error instanceof ApiError && error.status === 404
            ? 'No financial statements for this security'
            : 'Financial statements are unavailable right now'}
        </p>
      ) : (
        <>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-sm">
              <caption className="sr-only">
                {statement} statement, {period}
              </caption>
              <thead>
                <tr className="border-b border-hairline">
                  <th scope="col" className="h-10 pr-4 text-left font-normal text-secondary">
                    {period === 'annual' ? 'Fiscal year ending' : 'Quarter ending'}
                  </th>
                  {data.periods.map((p) => (
                    <th
                      key={p.end}
                      scope="col"
                      className="h-10 px-3 text-right font-mono text-xs font-normal text-muted"
                    >
                      {p.label}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {data.rows.map((row) => {
                  const term = ROW_TERM[row.key]
                  return (
                    <tr key={row.key} className="h-11">
                      <th scope="row" className="pr-4 text-left font-normal whitespace-nowrap">
                        <span className="inline-flex items-center gap-1">
                          {row.label}
                          {term && <HelpTip term={term} />}
                        </span>
                      </th>
                      {row.values.map((value, i) => (
                        <td key={data.periods[i]?.end ?? i} className="num px-3 text-right">
                          {formatStatementValue(value, row.per_share)}
                        </td>
                      ))}
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
          <p className="mt-3 font-mono text-xs text-muted">
            {data.currency} · Source: {SOURCE_LABEL[data.source] ?? data.source}
            {data.stale ? ' · source unavailable, showing last saved data' : ''}
          </p>
        </>
      )}
    </section>
  )
}
