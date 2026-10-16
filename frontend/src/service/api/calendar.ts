import { request } from '../request';

/** 日历订阅状态（含订阅地址） */
export function fetchCalendarStatus() {
  return request<Api.Calendar.Status>({ url: '/calendar/status', method: 'get' });
}
