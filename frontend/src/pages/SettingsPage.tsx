import { useState } from 'react'

import { ConfirmDialog } from '../components/ConfirmDialog'
import { HelpTip } from '../components/HelpTip'
import { useAccount, useResetAccount, useUpdateCommission } from '../hooks/trading'
import { formatPrice, num } from '../lib/format'

/** Paper account settings: commission and reset. */
export function SettingsPage() {
  const account = useAccount()
  const update = useUpdateCommission()
  const reset = useResetAccount()
  const [commission, setCommission] = useState<string | null>(null)
  const [startingCash, setStartingCash] = useState('100000')
  const [confirming, setConfirming] = useState(false)
  const [saved, setSaved] = useState<string | null>(null)

  const current = account.data?.commission ?? ''
  const commissionValue = commission ?? num(current)?.toFixed(2) ?? ''

  return (
    <div className="max-w-xl">
      <h1 className="text-3xl font-medium">Settings</h1>

      <section aria-labelledby="commission-heading" className="mt-8">
        <h2 id="commission-heading" className="flex items-center gap-1 text-xl font-medium">
          Commission <HelpTip term="commission" />
        </h2>
        <p className="mt-1 text-sm text-secondary">
          Charged on every filled order. Use 0 for no fees
        </p>
        <form
          className="mt-4 flex items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            update.mutate(commissionValue, {
              onSuccess: (a) => {
                setCommission(null)
                setSaved(`Commission set to ${formatPrice(num(a.commission))}`)
              },
            })
          }}
        >
          <span className="text-secondary">$</span>
          <input
            aria-label="Commission per trade"
            inputMode="decimal"
            value={commissionValue}
            onChange={(e) => {
              setCommission(e.target.value.replace(/[^0-9.]/g, ''))
              setSaved(null)
            }}
            className="num h-9 w-28 rounded-lg border border-hairline bg-raised px-3 text-sm focus:border-hairline-strong focus:bg-card focus:outline-none"
          />
          <button
            type="submit"
            className="h-9 rounded-lg bg-text px-4 text-sm font-medium text-page"
          >
            Save
          </button>
        </form>
        {update.isError && (
          <p role="alert" className="mt-2 text-sm text-down">
            {update.error.message}
          </p>
        )}
        {saved && (
          <p role="status" className="mt-2 text-sm text-secondary">
            {saved}
          </p>
        )}
      </section>

      <section aria-labelledby="reset-heading" className="mt-12 border-t border-hairline pt-8">
        <h2 id="reset-heading" className="text-xl font-medium">
          Reset paper account
        </h2>
        <p className="mt-1 text-sm text-secondary">
          Removes all positions, orders, and history and starts over with fresh cash
        </p>
        <div className="mt-4 flex items-center gap-2">
          <label htmlFor="starting-cash" className="text-sm text-secondary">
            Starting cash $
          </label>
          <input
            id="starting-cash"
            inputMode="numeric"
            value={startingCash}
            onChange={(e) => setStartingCash(e.target.value.replace(/[^0-9]/g, ''))}
            className="num h-9 w-36 rounded-lg border border-hairline bg-raised px-3 text-sm focus:border-hairline-strong focus:bg-card focus:outline-none"
          />
          <button
            type="button"
            onClick={() => setConfirming(true)}
            className="h-9 rounded-lg border border-hairline px-4 text-sm text-down hover:bg-raised"
          >
            Reset account
          </button>
        </div>
        {reset.isError && (
          <p role="alert" className="mt-2 text-sm text-down">
            {reset.error.message}
          </p>
        )}
        {reset.isSuccess && (
          <p role="status" className="mt-2 text-sm text-secondary">
            Account reset with {formatPrice(num(reset.data.cash))}
          </p>
        )}
      </section>

      {confirming && (
        <ConfirmDialog
          title="Reset your paper account?"
          confirmLabel="Reset"
          danger
          busy={reset.isPending}
          onCancel={() => setConfirming(false)}
          onConfirm={() => reset.mutate(startingCash, { onSettled: () => setConfirming(false) })}
        >
          All positions, orders, and trade history are deleted, and cash is set to{' '}
          {formatPrice(Number(startingCash))}. This cannot be undone.
        </ConfirmDialog>
      )}
    </div>
  )
}
