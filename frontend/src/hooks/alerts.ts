import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import * as api from '../api/alerts'

/** Notifications are polled every 30 s (Phase 7 replaces this with WebSockets). */
export const NOTIFICATION_POLL_MS = 30_000

export const useAlerts = () =>
  useQuery({ queryKey: ['alerts'], queryFn: api.fetchAlerts, refetchInterval: 60_000 })

export const useNotifications = () =>
  useQuery({
    queryKey: ['notifications'],
    queryFn: api.fetchNotifications,
    refetchInterval: NOTIFICATION_POLL_MS,
  })

function useAlertMutation<TArgs, TResult>(fn: (args: TArgs) => Promise<TResult>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ['alerts'] })
      client.invalidateQueries({ queryKey: ['notifications'] })
    },
  })
}

export const useCreateAlert = () => useAlertMutation(api.createAlert)
export const useUpdateAlert = () =>
  useAlertMutation(({ id, ...body }: { id: number; active?: boolean; threshold?: string }) =>
    api.updateAlert(id, body),
  )
export const useDeleteAlert = () => useAlertMutation(api.deleteAlert)
export const useMarkNotificationRead = () => useAlertMutation(api.markNotificationRead)
export const useMarkAllNotificationsRead = () =>
  useAlertMutation(() => api.markAllNotificationsRead())
