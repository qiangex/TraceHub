import { toQueryParams } from '../request/shared';
import { request } from '../request';

/** 解析成草稿，不落库 */
export function parseItemDraft(text: string, projectId?: number | null) {
  return request<Api.Ai.ParseDraft>({
    url: '/ai/parse',
    method: 'post',
    data: { text, project_id: projectId, use_llm: true }
  });
}

/** 一句话直接入库 */
export function quickCreateItem(text: string, projectId?: number | null) {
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
export function askQuestion(question: string, limit = 10, includeHistory = false) {
  return request<Api.Ai.AskAnswer>({
    url: '/ai/ask',
    method: 'post',
    data: { question, limit, use_llm: true, include_history: includeHistory }
  });
}

/** 模型配置列表 */
export function fetchAiProviders() {
  return request<Api.Ai.Provider[]>({ url: '/ai/providers', method: 'get' });
}

/** 新增模型配置 */
export function createAiProvider(payload: Api.Ai.ProviderCreatePayload) {
  return request<Api.Ai.Provider>({ url: '/ai/providers', method: 'post', data: payload });
}

/** 更新模型配置；api_key 留空表示不修改 */
export function updateAiProvider(id: number, payload: Api.Ai.ProviderUpdatePayload) {
  return request<Api.Ai.Provider>({ url: `/ai/providers/${id}`, method: 'patch', data: payload });
}

/** 删除模型配置 */
export function deleteAiProvider(id: number) {
  return request<void>({ url: `/ai/providers/${id}`, method: 'delete' });
}

/** 从模型服务刷新可用模型列表 */
export function refreshAiProviderModels(id: number) {
  return request<Api.Ai.ProviderModels>({ url: `/ai/providers/${id}/models`, method: 'get' });
}

/** 设为默认模型 */
export function setAiProviderDefault(id: number) {
  return request<Api.Ai.Provider>({ url: `/ai/providers/${id}/default`, method: 'post' });
}

/** 设为备用模型 */
export function setAiProviderFallback(id: number) {
  return request<Api.Ai.Provider>({ url: `/ai/providers/${id}/fallback`, method: 'post' });
}

/** AI 全局调用设置 */
export function fetchAiSettings() {
  return request<Api.Ai.Settings>({ url: '/ai/settings', method: 'get' });
}

/** 更新 AI 全局调用设置 */
export function updateAiSettings(payload: Api.Ai.SettingsUpdatePayload) {
  return request<Api.Ai.Settings>({ url: '/ai/settings', method: 'patch', data: payload });
}

/** 模型调用记录 */
export function fetchAiCallLogs(filters: Api.Ai.CallLogFilters = {}) {
  return request<Api.Common.PageResult<Api.Ai.CallLog>>({
    url: '/ai/call-logs',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 调用记录详情，含请求与响应正文 */
export function fetchAiCallLogDetail(id: number) {
  return request<Api.Ai.CallLogDetail>({ url: `/ai/call-logs/${id}`, method: 'get' });
}

/** 模型调用统计 */
export function fetchAiCallLogSummary(filters: Api.Ai.CallLogFilters = {}) {
  return request<Api.Ai.CallLogSummary>({
    url: '/ai/call-logs/summary',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 调用记录筛选项 */
export function fetchAiCallLogOptions() {
  return request<Api.Ai.CallLogOptions>({ url: '/ai/call-logs/options', method: 'get' });
}
