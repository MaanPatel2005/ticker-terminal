import { useState } from 'react'

import type { AlertCondition } from '../api/alerts'
import { useCreateAlert } from '../hooks/alerts'
import { describeAlert, parseDecimal } from '../lib/alerts'
import { Segmented } from './Segmented'

interface Props {
  /** Fixed symbol (stock page). Without it, a symbol box is shown. */
  symbol?: string
  /** Current price, to suggest a level and explain an already-met alert. */
  price?: number
  onCreated?: () => void
}

/** Create a price alert: above / below a price, or a daily move of some percent. */
export function CreateAlertForm({ symbol, price, onCreated }: Props) {
  const [condition, setCondition] = useState<AlertCondition>('price_above')
  const [threshold, setThreshold] = useState('')
  const [symbolText, setSymbolText] = useState('')
  const create = useCreateAlert()

  const target = (symbol ?? symbolText).trim().toUpperCase()
  const parsed = parseDecimal(threshold)
  const value = parsed.value == null ? NaN : Number(parsed.value)
  const valid = target !== '' && parsed.value != null && value > 0
  const percent = condition === 'day_move'
  const alreadyMet =
    price != null &&
    valid &&
    ((condition === 'price_above' && price >= value) ||
      (condition === 'price_below' && price <= value))

  const box =
    'num h-9 rounded-lg border border-hairline bg-raised px-3 text-sm focus:border-hairline-strong focus:bg-card focus:outline-none'

  return (
    <form
      aria-label="Create alert"
      onSubmit={(e) => {
        e.preventDefault()
        if (!valid) return
        create.mutate(
          { symbol: target, condition, threshold: parsed.value ?? '' },
          {
            onSuccess: () => {
              setThreshold('')
              setSymbolText('')
              onCreated?.()
            },
          },
        )
      }}
      className="space-y-3"
    >
      {symbol == null && (
        <label className="flex items-center justify-between gap-3 text-sm">
          <span className="text-secondary">Symbol</span>
          <input
            aria-label="Alert symbol"
            placeholder="AAPL"
            value={symbolText}
            onChange={(e) => setSymbolText(e.target.value.replace(/[^A-Za-z.-]/g, ''))}
            className={box + ' w-32 uppercase'}
          />
        </label>
      )}
      <Segmented
        label="Alert condition"
        value={condition}
        onChange={setCondition}
        options={[
          { value: 'price_above', label: 'Above' },
          { value: 'price_below', label: 'Below' },
          { value: 'day_move', label: 'Moves today' },
        ]}
      />
      <label className="flex items-center justify-between gap-3 text-sm">
        <span className="text-secondary">{percent ? 'Move of at least' : 'Price'}</span>
        <span className="flex items-center gap-1">
          {!percent && <span className="text-secondary">$</span>}
          <input
            aria-label={percent ? 'Percent move' : 'Alert price'}
            inputMode="decimal"
            placeholder={percent ? '5' : price != null ? price.toFixed(2) : '0.00'}
            value={threshold}
            onChange={(e) => setThreshold(e.target.value.replace(/[^0-9.,]/g, ''))}
            className={box + ' w-28 text-right'}
          />
          {percent && <span className="text-secondary">%</span>}
        </span>
      </label>
      {parsed.error && (
        <p role="alert" className="text-xs text-down">
          {parsed.error}
        </p>
      )}
      {valid && (
        <p className="text-xs text-secondary">
          {target}: {describeAlert({ condition, threshold: parsed.value ?? '' })}
          {percent ? ', up or down, since the previous close' : ''}.
          {alreadyMet && ' The price is already there, so this fires at the next check.'}
        </p>
      )}
      {create.isError && (
        <p role="alert" className="text-sm text-down">
          {create.error.message}
        </p>
      )}
      <button
        type="submit"
        disabled={!valid || create.isPending}
        className="h-10 w-full rounded-lg bg-accent text-sm font-medium text-accent-contrast transition-opacity duration-150 ease-soft disabled:opacity-40"
      >
        Create alert
      </button>
    </form>
  )
}
