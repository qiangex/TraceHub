import type { Attachment } from './attachment'
import type { Project } from './project'
import type { Tag } from './tag'
import type { UserBrief } from './user'

export type ItemType = 'requirement' | 'issue' | 'followup'
export type ItemStatus = 'pending' | 'in_progress' | 'done' | 'on_hold' | 'wont_do'
export type Priority = 'high' | 'medium' | 'low'
export type LogKind = 'comment' | 'status_change' | 'field_change' | 'system' | 'external'

/** 列表行。 */
export interface Item {
  id: number
  code: string
  type: ItemType
  title: string
  status: ItemStatus
  priority: Priority
  project_id?: number | null
  project?: Project | null
  assignee?: UserBrief | null
  due_date?: string | null
  tags: Tag[]
  last_activity_at: string
  created_at: string
  updated_at: string
}

export interface UpdateLog {
  id: number
  kind: LogKind
  body: string
  meta?: Record<string, unknown> | null
  author?: UserBrief | null
  occurred_at: string
}

/** 详情 = 列表行 + 正文 + 时间线 + 附件。 */
export interface ItemDetail extends Item {
  description?: string | null
  source?: string | null
  raw_text?: string | null
  reporter?: UserBrief | null
  completed_at?: string | null
  /** 外部工单编号，格式 <系统>:<编号> */
  external_ref?: string | null
  ai_meta?: Record<string, unknown> | null
  logs: UpdateLog[]
  attachments: Attachment[]
}

export interface ItemPayload {
  title: string
  type: ItemType
  description?: string | null
  project_id?: number | null
  source?: string | null
  assignee_id?: number | null
  status?: ItemStatus
  priority?: Priority
  due_date?: string | null
  external_ref?: string | null
  tag_ids?: number[]
}

/** 台账筛选条件，和后端查询参数一一对应。 */
export interface ItemFilters {
  q?: string
  project_id?: number | null
  type?: ItemType[]
  status?: ItemStatus[]
  priority?: Priority[]
  assignee_id?: number | null
  reporter_id?: number | null
  tag_id?: number | null
  due_before?: string | null
  due_after?: string | null
  created_after?: string | null
  created_before?: string | null
  completed_after?: string | null
  completed_before?: string | null
  overdue_only?: boolean
  stale_only?: boolean
  /** true 只看回收站里的记录 */
  deleted?: boolean
  include_deleted?: boolean
  sort?: string
  page?: number
  pageSize?: number
}

export interface ItemBatchPayload {
  ids: number[]
  status?: ItemStatus
  assignee_id?: number
  clear_assignee?: boolean
  add_tag_ids?: number[]
  remove_tag_ids?: number[]
}

export interface ItemBatchResult {
  updated: number
  missing: number[]
}

export interface BoardColumn {
  key: string
  label: string
  items: Item[]
}

/** 查重命中：一条可能的重复记录 + 相似度。 */
export interface SimilarHit {
  item: Item
  score: number
}
