import type { Item, ItemType, Priority, SimilarHit } from './item'

export interface AiStatus {
  enabled: boolean
  provider: string
  model: string
  fallback: string
}

/** 一句话解析出的草稿，确认后才落库。 */
export interface ParseDraft {
  type: ItemType
  title: string
  description?: string | null
  due_date?: string | null
  priority: Priority
  project_id?: number | null
  project_name?: string | null
  assignee_id?: number | null
  assignee_name?: string | null
  tag_ids: number[]
  tag_names: string[]
  matched: string[]
  confidence: number
  source: 'rule' | 'llm'
  similar: SimilarHit[]
}

export interface AskAnswer {
  question: string
  answer: string
  source: string
  conditions: string[]
  total: number
  items: Item[]
  query: Record<string, unknown>
}

export interface SummarizeResult {
  summary: string
  source: string
  log_count: number
}

export interface WeeklyReport {
  text: string
  stats: { days: number; created: number; completed: number; open: number; overdue: number }
  sections: Record<string, string[]>
  source: string
}
