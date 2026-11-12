import type { FlatResponseData } from '@sa/axios';
import { request } from '../request';

type ReminderResponse = FlatResponseData<unknown, Api.Reminder.List>;

/** 顶栏和今日行动共用同一页大小，首屏才能命中下方同一个 pending 请求。 */
export const REMINDER_PAGE_SIZE = 20;

/** 顶栏和工作台会同时请求同一份提醒，等首个请求返回后立即释放，避免首屏重复发送。 */
const pendingRequests = new Map<string, Promise<ReminderResponse>>();

/** 待处理提醒。scope=mine 只看我负责的；scope=all 看全部 */
export function fetchReminders(scope: Api.Reminder.Scope = 'mine', query: Api.Reminder.Query = {}) {
  const params = { scope, kind: query.kind, offset: query.offset ?? 0, limit: query.limit ?? REMINDER_PAGE_SIZE };
  const key = JSON.stringify(params);
  const pending = pendingRequests.get(key);
  if (pending) return pending;

  const response = request<Api.Reminder.List>({ url: '/ledger/reminders', method: 'get', params }).finally(() => {
    pendingRequests.delete(key);
  });

  pendingRequests.set(key, response);
  return response;
}
