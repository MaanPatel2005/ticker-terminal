import { apiGet, apiSend } from './client'

export type AlertCondition = 'price_above' | 'price_below' | 'day_move'

export interface Alert {
  id: number
  symbol: string
  condition: AlertCondition
  threshold: string // dollars, or a percent for day_move
  active: boolean
  created_at: string
  triggered_at: string | null
  trigger_value: string | null
}

export interface AppNotification {
  id: number
  alert_id: number | null
  symbol: string
  title: string
  message: string
  created_at: string
  read_at: string | null
}

export interface Notifications {
  unread: number
  items: AppNotification[]
}

export const fetchAlerts = () => apiGet<Alert[]>('/alerts')
export const createAlert = (body: {
  symbol: string
  condition: AlertCondition
  threshold: string
}) => apiSend<Alert>('POST', '/alerts', body)
export const updateAlert = (id: number, body: { active?: boolean; threshold?: string }) =>
  apiSend<Alert>('PATCH', '/alerts/' + id, body)
export const deleteAlert = (id: number) => apiSend<void>('DELETE', '/alerts/' + id)

export const fetchNotifications = () => apiGet<Notifications>('/notifications')
export const markNotificationRead = (id: number) =>
  apiSend<AppNotification>('POST', '/notifications/' + id + '/read')
export const markAllNotificationsRead = () =>
  apiSend<{ marked: number }>('POST', '/notifications/read-all')
