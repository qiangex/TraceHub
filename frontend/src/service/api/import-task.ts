import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 导入任务中心的解析能力 */
export function fetchImportOptions() {
  return request<Api.Document.Options>({ url: '/imports/options', method: 'get' });
}

/** 导入任务列表 */
export function fetchImportTasks(filters: Api.ImportTask.Filters = {}) {
  return request<Api.Common.PageResult<Api.ImportTask.Task>>({
    url: '/imports',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 各状态任务数量 */
export function fetchImportTaskStats() {
  return request<Api.ImportTask.Stats>({ url: '/imports/stats', method: 'get' });
}

/** 任务详情，包含持久化草稿和生成记录 */
export function fetchImportTask(id: number) {
  return request<Api.ImportTask.Detail>({ url: `/imports/${id}`, method: 'get' });
}

/** 批量创建导入任务，返回共享同一批次的独立任务 */
export function createImportTasks(payload: Api.ImportTask.CreatePayload) {
  return request<Api.ImportTask.BatchCreateResult>({
    url: '/imports',
    method: 'post',
    data: payload,
    timeout: 60000
  });
}

/** 重新解析失败或待核对的任务 */
export function retryImportTask(id: number) {
  return request<Api.ImportTask.Task>({ url: `/imports/${id}/retry`, method: 'post' });
}

/** 确认草稿并生成记录 */
export function commitImportTask(id: number, payload: Api.ImportTask.CommitPayload) {
  return request<Api.Document.CommitResult>({
    url: `/imports/${id}/commit`,
    method: 'post',
    data: payload,
    timeout: 240000
  });
}
