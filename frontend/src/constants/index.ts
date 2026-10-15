import type { ItemStatus, ItemType, LogKind, Priority } from '@/typings/api'

interface OptionMeta<T extends string> {
  value: T
  label: string
  color: string
}

export const ITEM_TYPES: OptionMeta<ItemType>[] = [
  { value: 'requirement', label: '需求', color: '#2563eb' },
  { value: 'issue', label: '整改问题', color: '#ea580c' },
  { value: 'followup', label: '待跟进', color: '#0891b2' },
]

export const ITEM_STATUSES: OptionMeta<ItemStatus>[] = [
  { value: 'pending', label: '待处理', color: '#64748b' },
  { value: 'in_progress', label: '处理中', color: '#2563eb' },
  { value: 'done', label: '已完成', color: '#15803d' },
  { value: 'on_hold', label: '挂起', color: '#b45309' },
  { value: 'wont_do', label: '不做', color: '#94a3b8' },
]

export const PRIORITIES: OptionMeta<Priority>[] = [
  { value: 'high', label: '高', color: '#dc2626' },
  { value: 'medium', label: '中', color: '#b45309' },
  { value: 'low', label: '低', color: '#64748b' },
]

export const LOG_KINDS: Record<LogKind, string> = {
  comment: '留言',
  status_change: '状态变更',
  field_change: '字段更新',
  system: '系统',
  external: '外部同步',
}

/** 未闭环状态：超期、提醒、待办都按这个集合判断。 */
export const OPEN_STATUSES: ItemStatus[] = ['pending', 'in_progress', 'on_hold']

export function labelOf<T extends string>(
  list: { value: T; label: string }[],
  value: T | null | undefined,
  fallback = '-',
): string {
  return list.find((entry) => entry.value === value)?.label ?? fallback
}

export function colorOf<T extends string>(
  list: { value: T; color: string }[],
  value: T | null | undefined,
  fallback = '#6b7280',
): string {
  return list.find((entry) => entry.value === value)?.color ?? fallback
}
