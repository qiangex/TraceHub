import { toQueryParams } from '../request/shared';
import { request } from '../request';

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

/** 模型配置列表 */
export function fetchAiProviders() {
  return request<Api.Ai.Provider[]>({ url: '/ai/providers', method: 'get' });
}

/** 新增模型配置 */
export function createAiProvider(payload: Api.Ai.ProviderPayload) {
  return request<Api.Ai.Provider>({ url: '/ai/providers', method: 'post', data: payload });
}

/** 更新模型配置；api_key 留空表示不修改 */
export function updateAiProvider(id: number, payload: Partial<Api.Ai.ProviderPayload>) {
  return request<Api.Ai.Provider>({ url: `/ai/providers/${id}`, method: 'patch', data: payload });
}

/** 删除模型配置 */
export function deleteAiProvider(id: number) {
  return request<void>({ url: `/ai/providers/${id}`, method: 'delete' });
}

/** 拉取模型服务支持的模型列表 */
export function fetchAiProviderModels(id: number) {
  return request<Api.Ai.ProviderModels>({ url: `/ai/providers/${id}/models`, method: 'get' });
}

/** 测试模型服务连接 */
export function testAiProviderConnection(id: number) {
  return request<Api.Ai.ProviderTestResult>({
    url: `/ai/providers/${id}/test-connection`,
    method: 'post'
  });
}

/** 发送测试对话 */
export function testAiProviderChat(id: number, model?: string | null) {
  return request<Api.Ai.ProviderTestResult>({
    url: `/ai/providers/${id}/test-chat`,
    method: 'post',
    data: { model: model || null, prompt: '请只回复 OK。' }
  });
}

/** 设为默认模型 */
export function setAiProviderDefault(id: number) {
  return request<Api.Ai.Provider>({ url: `/ai/providers/${id}/default`, method: 'post' });
}

/** 设为备用模型 */
export function setAiProviderFallback(id: number) {
  return request<Api.Ai.Provider>({ url: `/ai/providers/${id}/fallback`, method: 'post' });
}

/** 模型调用记录 */
export function fetchAiCallLogs(filters: Api.Ai.CallLogFilters = {}) {
  return request<Api.Common.PageResult<Api.Ai.CallLog>>({
    url: '/ai/call-logs',
    method: 'get',
    params: toQueryParams(filters)
  });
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
