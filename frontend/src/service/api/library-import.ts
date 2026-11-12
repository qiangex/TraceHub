import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 资料库导入：解析能力、导入任务与确认入库。 */

/** 导入任务中心的解析能力 */
export function fetchLibraryImportOptions() {
  return request<Api.LibraryImport.Options>({ url: '/library/import-tasks/options', method: 'get' });
}

/** 导入任务列表 */
export function fetchLibraryImportTasks(filters: Api.LibraryImportTask.Filters = {}) {
  return request<Api.Common.PageResult<Api.LibraryImportTask.Task>>({
    url: '/library/import-tasks',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 各状态任务数量 */
export function fetchLibraryImportTaskStats() {
  return request<Api.LibraryImportTask.Stats>({ url: '/library/import-tasks/stats', method: 'get' });
}

/** 任务详情，包含持久化草稿和生成记录 */
export function fetchLibraryImportTaskDetail(id: number) {
  return request<Api.LibraryImportTask.Detail>({ url: `/library/import-tasks/${id}`, method: 'get' });
}

/** 批量创建导入任务，返回共享同一批次的独立任务 */
export function createLibraryImportTasks(payload: Api.LibraryImportTask.CreatePayload) {
  return request<Api.LibraryImportTask.BatchCreateResult>({
    url: '/library/import-tasks',
    method: 'post',
    data: payload,
    timeout: 60000
  });
}

/** 重新解析失败或待核对的任务 */
export function retryLibraryImportTask(id: number) {
  return request<Api.LibraryImportTask.Task>({ url: `/library/import-tasks/${id}/retry`, method: 'post' });
}

/** 确认草稿并生成记录 */
export function commitLibraryImportTask(id: number, payload: Api.LibraryImportTask.CommitPayload) {
  return request<Api.LibraryImport.CommitResult>({
    url: `/library/import-tasks/${id}/commit`,
    method: 'post',
    data: payload,
    timeout: 240000
  });
}
