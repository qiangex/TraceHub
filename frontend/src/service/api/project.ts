import { request } from '../request';

/** 项目列表；下拉默认只取进行中项目 */
export function fetchProjects(includeArchived = false) {
  return request<Api.Project.ListItem[]>({
    url: '/projects',
    method: 'get',
    params: includeArchived ? { include_archived: true } : undefined
  });
}

/** 项目维度汇总 */
export function fetchProjectSummary() {
  return request<Api.Project.Summary[]>({ url: '/projects/summary', method: 'get' });
}

/** 新建项目 */
export function createProject(payload: Api.Project.Payload & { name: string }) {
  return request<Api.Project.ListItem>({ url: '/projects', method: 'post', data: payload });
}

/** 更新项目 */
export function updateProject(id: number, payload: Api.Project.Payload) {
  return request<Api.Project.ListItem>({ url: `/projects/${id}`, method: 'patch', data: payload });
}

/** 删除项目 */
export function deleteProject(id: number) {
  return request<void>({ url: `/projects/${id}`, method: 'delete' });
}
