import type { Item } from './item'

export type ReminderKind = 'overdue' | 'due_today' | 'due_soon' | 'stale'
export type ReminderLevel = 'danger' | 'warning' | 'info'

export interface Reminder {
  kind: ReminderKind
  level: ReminderLevel
  title: string
  detail: string
  item: Item
}

export interface ReminderSummary {
  total: number
  overdue: number
  due_today: number
  due_soon: number
  stale: number
}

export interface ReminderList {
  summary: ReminderSummary
  items: Reminder[]
}
