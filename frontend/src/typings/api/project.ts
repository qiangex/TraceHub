import type { UserBrief } from './user'

export interface Project {
  id: number
  name: string
  description?: string | null
  status: string
  sort_order: number
  owner?: UserBrief | null
  created_at: string
  updated_at: string
}

/** 项目维度汇总：项目页一屏看清每个项目还有多少待办。 */
export interface ProjectSummary {
  project_id: number
  name: string
  total: number
  pending: number
  in_progress: number
  done: number
  on_hold: number
  wont_do: number
  overdue: number
  stale: number
}

export interface ProjectPayload {
  name?: string
  description?: string | null
  owner_id?: number | null
  status?: string
  sort_order?: number
}
