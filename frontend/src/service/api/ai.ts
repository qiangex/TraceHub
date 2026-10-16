import { toQueryParams } from '../request/shared';
import { request } from '../request';

/** AI 能力状态 */
export function fetchAiStatus() {
  return request<Api.Ai.Status>({ url: '/ai/status', method: 'get' });
}

/** 解析成草稿，不落库 */
export function parseWithAi(text: string, projectId?: number | null) {
  return request<Api.Ai.ParseDraft>({
    url: '/ai/parse',
    method: 'post',
    data: { text, project_id: projectId, use_llm: true }
  });
}

/** 一句话直接入库 */
export function quickAddWithAi(text: string, projectId?: number | null) {
  return request<Api.Item.Detail>({
    url: '/ai/quick-add',
    method: 'post',
    data: { text, project_id: projectId }
  });
}

/** 相似记录查重 */
export function fetchSimilarItems(title: string, excludeId?: number) {
  return request<Api.Item.SimilarHit[]>({
    url: '/ai/similar',
    method: 'get',
    params: toQueryParams({ title, exclude_id: excludeId })
  });
}

/** 总结某条记录的跟进 */
export function summarizeItem(itemId: number) {
  return request<Api.Ai.SummarizeResult>({ url: `/ai/items/${itemId}/summarize`, method: 'post' });
}

/** 周期报表草稿 */
export function fetchWeeklyReport(days = 7, projectId?: number | null) {
  return request<Api.Ai.WeeklyReport>({
    url: '/ai/weekly-report',
    method: 'get',
    params: toQueryParams({ days, project_id: projectId })
  });
}

/** 问答式检索 */
export function askAi(question: string, limit = 10) {
  return request<Api.Ai.AskAnswer>({
    url: '/ai/ask',
    method: 'post',
    data: { question, limit, use_llm: true }
  });
}
