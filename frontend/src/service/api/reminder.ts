import type { FlatResponseData } from '@sa/axios';
import { request } from '../request';

type ReminderScope = 'mine' | 'all';
type ReminderResponse = FlatResponseData<unknown, Api.Reminder.List>;

/** 顶栏和工作台会同时请求同一份提醒，等首个请求返回后立即释放，避免首屏重复发送。 */
const pendingRequests = new Map<ReminderScope, Promise<ReminderResponse>>();

/** 待处理提醒。scope=mine 只看我负责的；scope=all 看全部 */
export function fetchReminders(scope: ReminderScope = 'mine') {
  const pending = pendingRequests.get(scope);
  if (pending) return pending;

  const response = request<Api.Reminder.List>({ url: '/reminders', method: 'get', params: { scope } }).finally(() => {
    pendingRequests.delete(scope);
  });

  pendingRequests.set(scope, response);
  return response;
}
