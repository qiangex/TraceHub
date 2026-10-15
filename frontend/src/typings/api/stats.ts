import type { CountBucket } from './common'

export interface Overview {
  total: number
  open_total: number
  overdue: number
  stale: number
  due_today: number
  by_status: CountBucket[]
  by_type: CountBucket[]
  by_priority: CountBucket[]
}

export interface TrendPoint {
  day: string
  created: number
  completed: number
}

export interface WorkloadItem {
  user_id: number
  display_name: string
  open_count: number
}
