import { request } from '@/service/request'
import { toQueryParams } from '@/service/request/shared'
import type { AiStatus, AskAnswer, ItemDetail, ParseDraft, SimilarHit, SummarizeResult, WeeklyReport } from '@/typings/api'

export function fetchAiStatus() {
  return request<AiStatus>({ url: '/ai/status', method: 'get' })
}

/** 解析成草稿，不落库。 */
export function parseWithAi(text: string, projectId?: number | null) {
  return request<ParseDraft>({
    url: '/ai/parse',
    method: 'post',
    data: { text, project_id: projectId, use_llm: true },
  })
}

/** 一句话直接入库。 */
export function quickAddWithAi(text: string, projectId?: number | null) {
  return request<ItemDetail>({ url: '/ai/quick-add', method: 'post', data: { text, project_id: projectId } })
}

export function fetchSimilarItems(title: string, excludeId?: number) {
  return request<SimilarHit[]>({
    url: '/ai/similar',
    method: 'get',
    params: toQueryParams({ title, exclude_id: excludeId }),
  })
}

export function summarizeItem(itemId: number) {
  return request<SummarizeResult>({ url: `/ai/items/${itemId}/summarize`, method: 'post' })
}

export function fetchWeeklyReport(days = 7, projectId?: number | null) {
  return request<WeeklyReport>({
    url: '/ai/weekly-report',
    method: 'get',
    params: toQueryParams({ days, project_id: projectId }),
  })
}

export function askAi(question: string, limit = 10) {
  return request<AskAnswer>({ url: '/ai/ask', method: 'post', data: { question, limit, use_llm: true } })
}
