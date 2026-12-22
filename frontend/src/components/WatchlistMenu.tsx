import { Check, Plus } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { useAddToWatchlist, useRemoveFromWatchlist, useWatchlists } from '../hooks/trading'

/** "Watchlists" button on a stock page: tick the lists this symbol belongs to. */
export function WatchlistMenu({ symbol }: { symbol: string }) {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const lists = useWatchlists()
  const add = useAddToWatchlist()
  const remove = useRemoveFromWatchlist()
  const inAny = lists.data?.some((w) => w.symbols.includes(symbol)) ?? false

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false)
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [open])

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="flex h-8 items-center gap-1.5 rounded-lg border border-hairline px-3 text-sm transition-colors duration-150 ease-soft hover:bg-raised"
      >
        {inAny ? (
          <Check size={16} strokeWidth={1.5} aria-hidden />
        ) : (
          <Plus size={16} strokeWidth={1.5} aria-hidden />
        )}
        Watchlists
      </button>
      {open && (
        <ul
          aria-label="Add to watchlists"
          className="rise-in absolute top-10 right-0 z-30 w-56 rounded-xl border border-hairline bg-card p-1 shadow-float"
        >
          {(lists.data ?? []).map((w) => {
            const checked = w.symbols.includes(symbol)
            return (
              <li key={w.id}>
                <label className="flex h-9 cursor-pointer items-center gap-2 rounded-lg px-3 text-sm hover:bg-raised">
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      checked
                        ? remove.mutate({ id: w.id, symbol })
                        : add.mutate({ id: w.id, symbol })
                    }
                    className="accent-[var(--accent)]"
                  />
                  <span className="truncate">{w.name}</span>
                </label>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
