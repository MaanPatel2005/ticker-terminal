import { http, HttpResponse } from 'msw'

import type { Alert, AppNotification } from '../api/alerts'

/** In-memory alerts and notifications behind the fake API. Reset after every test. */
interface Store {
  alerts: Alert[]
  notifications: AppNotification[]
  lastCreate: Record<string, unknown> | null
  /** How many times GET /api/notifications has been answered. */
  notificationFetches: number
}

const fresh = (): Store => ({
  alerts: [],
  notifications: [],
  lastCreate: null,
  notificationFetches: 0,
})

export let alertsStore = fresh()
export const resetAlertsStore = () => {
  alertsStore = fresh()
}

let nextId = 100

export function addNotification(title: string, read = false, symbol = 'AAPL'): AppNotification {
  const note: AppNotification = {
    id: nextId++,
    alert_id: null,
    symbol,
    title,
    message: title + '.',
    created_at: new Date().toISOString(),
    read_at: read ? new Date().toISOString() : null,
  }
  alertsStore.notifications.unshift(note)
  return note
}

export function addAlert(values: Partial<Alert> = {}): Alert {
  const alert: Alert = {
    id: nextId++,
    symbol: 'AAPL',
    condition: 'price_above',
    threshold: '250',
    active: true,
    created_at: new Date().toISOString(),
    triggered_at: null,
    trigger_value: null,
    ...values,
  }
  alertsStore.alerts.push(alert)
  return alert
}

export const alertsHandlers = [
  http.get('/api/alerts', () => HttpResponse.json(alertsStore.alerts)),
  http.post('/api/alerts', async ({ request }) => {
    const body = (await request.json()) as Pick<Alert, 'symbol' | 'condition' | 'threshold'>
    alertsStore.lastCreate = body
    if (body.symbol === 'ZZZZ') {
      return HttpResponse.json({ detail: 'Unknown symbol: ZZZZ' }, { status: 404 })
    }
    return HttpResponse.json(addAlert(body), { status: 201 })
  }),
  http.patch('/api/alerts/:id', async ({ params, request }) => {
    const alert = alertsStore.alerts.find((a) => a.id === Number(params.id))!
    const body = (await request.json()) as { active?: boolean }
    if (body.active === true)
      Object.assign(alert, { active: true, triggered_at: null, trigger_value: null })
    if (body.active === false) alert.active = false
    return HttpResponse.json(alert)
  }),
  http.delete('/api/alerts/:id', ({ params }) => {
    alertsStore.alerts = alertsStore.alerts.filter((a) => a.id !== Number(params.id))
    return new HttpResponse(null, { status: 204 })
  }),
  http.get('/api/notifications', () => {
    alertsStore.notificationFetches += 1
    return HttpResponse.json({
      unread: alertsStore.notifications.filter((n) => !n.read_at).length,
      items: alertsStore.notifications,
    })
  }),
  http.post('/api/notifications/read-all', () => {
    let marked = 0
    for (const n of alertsStore.notifications) {
      if (!n.read_at) {
        n.read_at = new Date().toISOString()
        marked += 1
      }
    }
    return HttpResponse.json({ marked })
  }),
  http.post('/api/notifications/:id/read', ({ params }) => {
    const note = alertsStore.notifications.find((n) => n.id === Number(params.id))!
    note.read_at = new Date().toISOString()
    return HttpResponse.json(note)
  }),
]
