import { CircleHelp } from 'lucide-react'
import { useEffect, useId, useRef, useState } from 'react'

import { GLOSSARY, type GlossaryEntry, type GlossaryTerm } from '../help/glossary'

interface Props {
  term: GlossaryTerm
  /** Open the popover toward the left edge (for items near the right of the screen). */
  align?: 'left' | 'right'
}

/** A small "?" button that explains a financial term in a popover. */
export function HelpTip({ term, align = 'left' }: Props) {
  const entry: GlossaryEntry = GLOSSARY[term]
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLSpanElement>(null)
  const id = useId()

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    const onClick = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClick)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClick)
    }
  }, [open])

  return (
    <span ref={rootRef} className="relative inline-flex align-middle">
      <button
        type="button"
        aria-label={`What is ${entry.title}?`}
        aria-expanded={open}
        aria-controls={open ? id : undefined}
        onClick={() => setOpen((o) => !o)}
        className="grid h-5 w-5 place-items-center rounded-full text-muted transition-colors duration-150 ease-soft hover:text-text aria-expanded:text-accent"
      >
        <CircleHelp size={14} strokeWidth={1.5} aria-hidden />
      </button>
      {open && (
        <div
          id={id}
          role="dialog"
          aria-label={entry.title}
          className={`rise-in absolute top-7 z-30 w-80 rounded-xl border border-hairline bg-card p-4 text-left shadow-float ${
            align === 'right' ? 'right-0' : 'left-0'
          }`}
        >
          <p className="text-[15px] font-medium text-text">{entry.title}</p>
          <p className="mt-2 text-sm text-secondary">{entry.what}</p>
          {entry.how && <HelpSection label="How it’s calculated" text={entry.how} />}
          <HelpSection label="Why it matters" text={entry.why} />
          {entry.watch && <HelpSection label="Watch out for" text={entry.watch} />}
        </div>
      )}
    </span>
  )
}

function HelpSection({ label, text }: { label: string; text: string }) {
  return (
    <div className="mt-3">
      <p className="font-mono text-xs text-muted">{label}</p>
      <p className="mt-1 text-sm text-secondary">{text}</p>
    </div>
  )
}
