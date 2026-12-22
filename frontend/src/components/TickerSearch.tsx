import { Search } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router'

import type { SymbolInfo } from '../api/market'
import { useDebounced } from '../hooks/useDebounced'
import { useSymbolSearch } from '../hooks/market'

/** Ticker search box with autocomplete. Press "/" anywhere to focus it. */
export function TickerSearch() {
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)
  const query = useDebounced(text, 150)
  const { data: results = [] } = useSymbolSearch(query)
  const inputRef = useRef<HTMLInputElement>(null)
  const navigate = useNavigate()
  const listId = useId()

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement
      const typing = ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)
      if (e.key === '/' && !typing) {
        e.preventDefault()
        inputRef.current?.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [])

  const showList = open && text.trim().length > 0 && results.length > 0

  function choose(item: SymbolInfo) {
    navigate(`/stocks/${item.symbol}`)
    setText('')
    setOpen(false)
    inputRef.current?.blur()
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      setActive((i) => Math.max(0, Math.min(i + 1, results.length - 1)))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setActive((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter' && results.length > 0) {
      e.preventDefault()
      choose(results[Math.max(0, Math.min(active, results.length - 1))])
    } else if (e.key === 'Escape') {
      setOpen(false)
      inputRef.current?.blur()
    }
  }

  return (
    <div className="relative w-full max-w-sm">
      <Search
        size={16}
        strokeWidth={1.5}
        aria-hidden
        className="pointer-events-none absolute top-1/2 left-3 -translate-y-1/2 text-muted"
      />
      <input
        ref={inputRef}
        type="text"
        role="combobox"
        aria-label="Search stocks and ETFs"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList ? `${listId}-${active}` : undefined}
        placeholder="Search"
        value={text}
        autoComplete="off"
        spellCheck={false}
        onChange={(e) => {
          setText(e.target.value)
          setActive(0)
          setOpen(true)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onKeyDown={onKeyDown}
        className="h-9 w-full rounded-lg border border-hairline bg-raised pr-10 pl-9 text-sm text-text transition-colors duration-150 ease-soft placeholder:text-muted focus:border-hairline-strong focus:bg-card focus:outline-none"
      />
      <kbd className="pointer-events-none absolute top-1/2 right-2.5 -translate-y-1/2 rounded border border-hairline-strong px-1.5 font-mono text-xs leading-5 text-muted">
        /
      </kbd>

      {showList && (
        <ul
          id={listId}
          role="listbox"
          aria-label="Matching symbols"
          className="rise-in absolute top-11 right-0 left-0 z-30 overflow-hidden rounded-xl border border-hairline bg-card p-1 shadow-float"
        >
          {results.map((item, i) => (
            <li
              key={item.symbol}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault()
                choose(item)
              }}
              onMouseEnter={() => setActive(i)}
              className={`flex h-10 cursor-pointer items-center gap-3 rounded-lg px-3 ${
                i === active ? 'bg-raised' : ''
              }`}
            >
              <span className="w-16 shrink-0 text-sm font-medium">{item.symbol}</span>
              <span className="truncate text-sm text-secondary">{item.name}</span>
              <span className="ml-auto shrink-0 font-mono text-xs text-muted">
                {item.type === 'etf' ? 'ETF' : item.category}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
