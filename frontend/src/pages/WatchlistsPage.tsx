import { X } from 'lucide-react'
import { useState } from 'react'

import { AddSymbol } from '../components/AddSymbol'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { QuoteList } from '../components/QuoteList'
import { useQuotes } from '../hooks/market'
import {
  useAddToWatchlist,
  useCreateWatchlist,
  useDeleteWatchlist,
  useRemoveFromWatchlist,
  useRenameWatchlist,
  useWatchlists,
} from '../hooks/trading'

/** Named lists of symbols with live (delayed) quotes. */
export function WatchlistsPage() {
  const lists = useWatchlists()
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [newName, setNewName] = useState('')
  const [renaming, setRenaming] = useState<string | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const create = useCreateWatchlist()
  const rename = useRenameWatchlist()
  const remove = useDeleteWatchlist()
  const addSymbol = useAddToWatchlist()
  const removeSymbol = useRemoveFromWatchlist()

  const all = lists.data ?? []
  const current = all.find((w) => w.id === selectedId) ?? all[0]
  const quotes = useQuotes(current?.symbols ?? [])

  return (
    <div className="max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-3xl font-medium">Watchlists</h1>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (!newName.trim()) return
            create.mutate(newName.trim(), {
              onSuccess: (w) => {
                setSelectedId(w.id)
                setNewName('')
              },
            })
          }}
          className="flex gap-2"
        >
          <input
            aria-label="New watchlist name"
            placeholder="New list name"
            value={newName}
            maxLength={60}
            onChange={(e) => setNewName(e.target.value)}
            className="h-9 w-48 rounded-lg border border-hairline bg-raised px-3 text-sm placeholder:text-muted focus:border-hairline-strong focus:bg-card focus:outline-none"
          />
          <button
            type="submit"
            className="h-9 rounded-lg bg-text px-4 text-sm font-medium text-page"
          >
            Create
          </button>
        </form>
      </div>

      <div
        role="tablist"
        aria-label="Watchlists"
        className="mt-6 flex flex-wrap gap-1 border-b border-hairline"
      >
        {all.map((w) => (
          <button
            key={w.id}
            role="tab"
            aria-selected={w.id === current?.id}
            onClick={() => setSelectedId(w.id)}
            className={`-mb-px h-10 border-b-2 px-3 text-sm transition-colors duration-150 ease-soft ${
              w.id === current?.id
                ? 'border-accent text-text'
                : 'border-transparent text-secondary hover:text-text'
            }`}
          >
            {w.name} <span className="font-mono text-xs text-muted">{w.symbols.length}</span>
          </button>
        ))}
      </div>

      {current && (
        <section aria-label={current.name} className="mt-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            {renaming == null ? (
              <h2 className="text-xl font-medium">{current.name}</h2>
            ) : (
              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  if (renaming.trim()) rename.mutate({ id: current.id, name: renaming.trim() })
                  setRenaming(null)
                }}
              >
                <input
                  aria-label="Watchlist name"
                  autoFocus
                  value={renaming}
                  maxLength={60}
                  onChange={(e) => setRenaming(e.target.value)}
                  onBlur={() => setRenaming(null)}
                  className="h-9 rounded-lg border border-hairline-strong bg-card px-3 text-base"
                />
              </form>
            )}
            <div className="flex items-center gap-2">
              <AddSymbol
                exclude={current.symbols}
                onAdd={(symbol) => addSymbol.mutate({ id: current.id, symbol })}
              />
              <button
                type="button"
                onClick={() => setRenaming(current.name)}
                className="h-9 rounded-lg px-3 text-sm text-secondary hover:bg-raised hover:text-text"
              >
                Rename
              </button>
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                className="h-9 rounded-lg px-3 text-sm text-secondary hover:bg-raised hover:text-down"
              >
                Delete
              </button>
            </div>
          </div>

          <div className="mt-4">
            {current.symbols.length === 0 ? (
              <p className="py-6 text-sm text-secondary">This list is empty. Add a symbol above</p>
            ) : quotes.data ? (
              <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-2">
                <QuoteList quotes={quotes.data} />
                <ul className="divide-y divide-transparent">
                  {quotes.data.map((q) => (
                    <li key={q.symbol} className="flex h-14 items-center">
                      <button
                        type="button"
                        aria-label={`Remove ${q.symbol}`}
                        onClick={() => removeSymbol.mutate({ id: current.id, symbol: q.symbol })}
                        className="grid h-8 w-8 place-items-center rounded-lg text-muted hover:bg-raised hover:text-text"
                      >
                        <X size={16} strokeWidth={1.5} aria-hidden />
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="py-6 text-sm text-muted">Loading quotes</p>
            )}
          </div>
        </section>
      )}

      {confirmDelete && current && (
        <ConfirmDialog
          title={`Delete “${current.name}”?`}
          confirmLabel="Delete"
          danger
          busy={remove.isPending}
          onCancel={() => setConfirmDelete(false)}
          onConfirm={() =>
            remove.mutate(current.id, {
              onSuccess: () => {
                setConfirmDelete(false)
                setSelectedId(null)
              },
            })
          }
        >
          The list and its {current.symbols.length} symbols are removed. This cannot be undone.
        </ConfirmDialog>
      )}
    </div>
  )
}
