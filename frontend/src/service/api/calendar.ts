import { request } from '@/service/request'
import type { CalendarStatus } from '@/typings/api'

export function fetchCalendarStatus() {
  return request<CalendarStatus>({ url: '/calendar/status', method: 'get' })
}
