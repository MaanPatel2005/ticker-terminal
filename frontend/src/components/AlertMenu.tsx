import { BellPlus } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import { CreateAlertForm } from './CreateAlertForm'
import { HelpTip } from './HelpTip'

/** "Alert" button on a stock page that opens a create-alert form for that symbol. */
export function AlertMenu({ symbol, price }: { symbol: string; price: number }) {
  const [open, setOpen] = useState(false)
  const [created, setCreated] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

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
        onClick={() => {
          setOpen((o) => !o)
          setCreated(false)
        }}
        className="flex h-8 items-center gap-1.5 rounded-lg border border-hairline px-3 text-sm transition-colors duration-150 ease-soft hover:bg-raised"
      >
        <BellPlus size={16} strokeWidth={1.5} aria-hidden />
        Alert
      </button>
      {open && (
        <div
          role="dialog"
          aria-label={'New alert for ' + symbol}
          className="rise-in absolute top-10 right-0 z-30 w-80 rounded-xl border border-hairline bg-card p-4 shadow-float"
        >
          <p className="mb-3 flex items-center gap-1 text-[15px] font-medium">
            New alert for {symbol} <HelpTip term="price_alert" />
          </p>
          {created ? (
            <p role="status" className="text-sm text-secondary">
              Alert created. You will see it under the bell when it fires.
            </p>
          ) : (
            <CreateAlertForm symbol={symbol} price={price} onCreated={() => setCreated(true)} />
          )}
        </div>
      )}
    </div>
  )
}
