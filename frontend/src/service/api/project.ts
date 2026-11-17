import { request } from '../request';
import { toQueryParams } from '../request/shared';

/** 项目列表；下拉默认只取进行中项目 */
export function fetchProjects(includeArchived = false) {
  return request<Api.Project.ListItem[]>({
    url: '/ledger/projects',
    method: 'get',
    params: toQueryParams({ include_archived: includeArchived || undefined })
  });
}

/** 项目维度汇总 */
export function fetchProjectSummaries() {
  return request<Api.Project.Summary[]>({ url: '/ledger/projects/summary', method: 'get' });
}

/** 新建项目 */
export function createProject(payload: Api.Project.CreatePayload) {
  return request<Api.Project.ListItem>({ url: '/ledger/projects', method: 'post', data: payload });
}

/** 更新项目 */
export function updateProject(id: number, payload: Api.Project.UpdatePayload) {
  return request<Api.Project.ListItem>({ url: `/ledger/projects/${id}`, method: 'patch', data: payload });
}

/** 删除项目 */
export function deleteProject(id: number) {
  return request<void>({ url: `/ledger/projects/${id}`, method: 'delete' });
}
