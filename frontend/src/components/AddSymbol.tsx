import { useState } from 'react'

import { useDebounced } from '../hooks/useDebounced'
import { useSymbolSearch } from '../hooks/market'

/** A small search box that adds the chosen symbol (Enter picks the top match). */
export function AddSymbol({
  onAdd,
  exclude,
}: {
  onAdd: (symbol: string) => void
  exclude: string[]
}) {
  const [text, setText] = useState('')
  const query = useDebounced(text, 150)
  const { data = [] } = useSymbolSearch(query)
  const matches = data.filter((s) => !exclude.includes(s.symbol)).slice(0, 5)

  function add(symbol: string) {
    onAdd(symbol)
    setText('')
  }

  return (
    <div className="relative w-64">
      <input
        aria-label="Add a symbol"
        placeholder="Add a symbol"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && matches[0]) add(matches[0].symbol)
        }}
        className="h-9 w-full rounded-lg border border-hairline bg-raised px-3 text-sm placeholder:text-muted focus:border-hairline-strong focus:bg-card focus:outline-none"
      />
      {text.trim() && matches.length > 0 && (
        <ul
          aria-label="Symbols to add"
          className="absolute top-10 right-0 left-0 z-30 rounded-xl border border-hairline bg-card p-1 shadow-float"
        >
          {matches.map((m) => (
            <li key={m.symbol}>
              <button
                type="button"
                onClick={() => add(m.symbol)}
                className="flex h-9 w-full items-center gap-3 rounded-lg px-3 text-left text-sm hover:bg-raised"
              >
                <span className="w-14 font-medium">{m.symbol}</span>
                <span className="truncate text-secondary">{m.name}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
