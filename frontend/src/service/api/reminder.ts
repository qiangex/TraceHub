import { request } from '../request';

/** 待处理提醒。scope=mine 只看我负责的；scope=all 看全部 */
export function fetchReminders(scope: 'mine' | 'all' = 'mine') {
  return request<Api.Reminder.List>({ url: '/reminders', method: 'get', params: { scope } });
}
