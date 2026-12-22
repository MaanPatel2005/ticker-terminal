import { Bell, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link } from 'react-router'

import type { AppNotification } from '../api/alerts'
import {
  useMarkAllNotificationsRead,
  useMarkNotificationRead,
  useNotifications,
} from '../hooks/alerts'
import { formatRelative } from '../lib/format'

const TOAST_MS = 8000
const VISIBLE_TOASTS = 3

/** Bell with an unread count, a dropdown of recent notifications, and pop-ups for new ones. */
export function NotificationBell() {
  const { data } = useNotifications()
  const markRead = useMarkNotificationRead()
  const markAll = useMarkAllNotificationsRead()
  const [open, setOpen] = useState(false)
  const [toasts, setToasts] = useState<AppNotification[]>([])
  const newest = useRef<number | null>(null)
  const rootRef = useRef<HTMLDivElement>(null)

  // Pop up notifications that arrive while the app is open (not ones from before).
  // Every arrival is queued; three show at a time and the next appears as one
  // is dismissed or expires, so a burst of alerts never loses a pop-up.
  useEffect(() => {
    if (!data) return
    const maxId = Math.max(0, ...data.items.map((n) => n.id))
    if (newest.current !== null) {
      const fresh = data.items
        .filter((n) => n.id > (newest.current ?? 0) && !n.read_at)
        .sort((a, b) => a.id - b.id)
      if (fresh.length) setToasts((queue) => [...queue, ...fresh])
    }
    newest.current = Math.max(newest.current ?? 0, maxId)
  }, [data])

  const visible = toasts.slice(0, VISIBLE_TOASTS)
  const oldestVisible = visible[0]?.id

  useEffect(() => {
    if (oldestVisible === undefined) return
    const id = setTimeout(
      () => setToasts((queue) => queue.filter((t) => t.id !== oldestVisible)),
      TOAST_MS,
    )
    return () => clearTimeout(id)
  }, [oldestVisible])

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => !rootRef.current?.contains(e.target as Node) && setOpen(false)
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [open])

  const unread = data?.unread ?? 0
  const label = unread ? 'Notifications, ' + unread + ' unread' : 'Notifications'

  return (
    <div ref={rootRef} className="relative">
      <button
        type="button"
        aria-label={label}
        aria-expanded={open}
        title={label}
        onClick={() => setOpen((o) => !o)}
        className="relative grid h-9 w-9 place-items-center rounded-lg text-muted transition-colors duration-150 ease-soft hover:bg-raised hover:text-text"
      >
        <Bell size={18} strokeWidth={1.5} aria-hidden />
        {unread > 0 && (
          <span
            aria-hidden
            className="num absolute top-1 right-1 grid h-4 min-w-4 place-items-center rounded-full bg-accent px-1 text-[10px] font-medium text-accent-contrast"
          >
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="rise-in absolute top-11 right-0 z-30 w-80 rounded-xl border border-hairline bg-card shadow-float"
        >
          <div className="flex items-center justify-between border-b border-hairline px-4 py-3">
            <span className="text-[15px] font-medium">Notifications</span>
            <button
              type="button"
              disabled={!unread}
              onClick={() => markAll.mutate(undefined)}
              className="text-xs text-secondary hover:text-text disabled:opacity-40"
            >
              Mark all read
            </button>
          </div>
          {!data?.items.length ? (
            <p className="px-4 py-6 text-sm text-secondary">
              No notifications yet. Create a price alert on the{' '}
              <Link to="/alerts" onClick={() => setOpen(false)} className="underline">
                Alerts
              </Link>{' '}
              page
            </p>
          ) : (
            <ul className="max-h-96 divide-y divide-hairline overflow-y-auto">
              {data.items.map((n) => (
                <li key={n.id}>
                  <Link
                    to={'/stocks/' + n.symbol}
                    onClick={() => {
                      if (!n.read_at) markRead.mutate(n.id)
                      setOpen(false)
                    }}
                    className="flex gap-3 px-4 py-3 hover:bg-raised"
                  >
                    <span
                      aria-hidden
                      className={
                        'mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ' + (n.read_at ? '' : 'bg-accent')
                      }
                    />
                    <span className="min-w-0">
                      <span
                        className={
                          'block text-sm ' + (n.read_at ? 'text-secondary' : 'font-medium')
                        }
                      >
                        {n.title}
                      </span>
                      <span className="mt-0.5 block text-xs text-secondary">{n.message}</span>
                      <span className="mt-1 block font-mono text-xs text-muted">
                        {formatRelative(new Date(n.created_at))}
                      </span>
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
          <Link
            to="/alerts"
            onClick={() => setOpen(false)}
            className="block border-t border-hairline px-4 py-2.5 text-center text-xs text-secondary hover:text-text"
          >
            Manage alerts
          </Link>
        </div>
      )}

      {/* Rendered into <body>: the header's backdrop blur would otherwise become the
          containing block for this fixed list and push it off the top of the screen. */}
      {visible.length > 0 &&
        createPortal(
          <ol
            aria-label="New alerts"
            className="fixed right-6 bottom-6 z-50 flex w-80 flex-col gap-2"
          >
            {visible.map((t) => (
              <li
                key={t.id}
                role="status"
                className="rise-in flex items-start gap-3 rounded-xl border border-hairline bg-card p-4 shadow-float"
              >
                <Bell
                  size={16}
                  strokeWidth={1.5}
                  aria-hidden
                  className="mt-0.5 shrink-0 text-accent"
                />
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium">{t.title}</span>
                  <span className="mt-0.5 block text-xs text-secondary">{t.message}</span>
                </span>
                <button
                  type="button"
                  aria-label="Dismiss"
                  onClick={() => setToasts((all) => all.filter((x) => x.id !== t.id))}
                  className="text-muted hover:text-text"
                >
                  <X size={14} strokeWidth={1.5} aria-hidden />
                </button>
              </li>
            ))}
          </ol>,
          document.body,
        )}
    </div>
  )
}
