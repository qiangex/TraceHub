import type { Item, ItemStatus } from '@/typings/api'
import { daysFromToday } from './common'

/** 已经结束的状态，不再算超期。 */
const CLOSED_STATUSES: ItemStatus[] = ['done', 'wont_do']

export function isClosed(status: ItemStatus): boolean {
  return CLOSED_STATUSES.includes(status)
}

/** 过了截止日期且还没结束。 */
export function isOverdue(item: Pick<Item, 'due_date' | 'status'>): boolean {
  if (isClosed(item.status) || !item.due_date) return false
  const days = daysFromToday(item.due_date)
  return days !== null && days < 0
}

/** 截止日期还有几天到期；今天到期返回 0。 */
export function dueLabel(item: Pick<Item, 'due_date' | 'status'>): string | null {
  if (isClosed(item.status)) return null
  const days = daysFromToday(item.due_date)
  if (days === null) return null
  if (days === 0) return '今天到期'
  if (days === 1) return '明天到期'
  return null
}
