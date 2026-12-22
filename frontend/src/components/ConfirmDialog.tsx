import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'

interface Props {
  title: string
  children: React.ReactNode
  confirmLabel: string
  onConfirm: () => void
  onCancel: () => void
  busy?: boolean
  danger?: boolean
}

/**
 * A small modal for confirming an action. Escape or the backdrop cancels.
 *
 * Rendered into document.body: callers such as the trade panel sit inside a
 * sticky sidebar, which makes its own stacking context, so a fixed overlay
 * there would paint under the price chart and lose its clicks.
 */
export function ConfirmDialog({
  title,
  children,
  confirmLabel,
  onConfirm,
  onCancel,
  busy,
  danger,
}: Props) {
  const confirmRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    confirmRef.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onCancel()
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onCancel])

  return createPortal(
    <div
      className="fixed inset-0 z-40 grid place-items-center bg-black/40 p-4"
      onMouseDown={onCancel}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onMouseDown={(e) => e.stopPropagation()}
        className="rise-in w-full max-w-sm rounded-2xl border border-hairline bg-card p-6 shadow-float"
      >
        <h2 className="text-lg font-medium">{title}</h2>
        <div className="mt-3 text-sm text-secondary">{children}</div>
        <div className="mt-6 flex justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="h-10 rounded-lg px-4 text-sm text-secondary transition-colors duration-150 ease-soft hover:bg-raised hover:text-text"
          >
            Cancel
          </button>
          <button
            ref={confirmRef}
            type="button"
            disabled={busy}
            onClick={onConfirm}
            className={`h-10 rounded-lg px-4 text-sm font-medium transition-colors duration-150 ease-soft disabled:opacity-60 ${
              danger ? 'bg-down text-white' : 'bg-text text-page'
            }`}
          >
            {busy ? 'Working' : confirmLabel}
          </button>
        </div>
      </div>
    </div>,
    document.body,
  )
}
