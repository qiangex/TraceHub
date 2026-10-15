import { request } from '@/service/request'
import type { ReminderList } from '@/typings/api'

/** scope=mine 只看我负责的；scope=all 看全部。 */
export function fetchReminders(scope: 'mine' | 'all' = 'mine') {
  return request<ReminderList>({ url: '/reminders', method: 'get', params: { scope } })
}
