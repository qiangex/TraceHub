import { toQueryParams } from '../request/shared';
import { request } from '../request';

/** 总览 */
export function fetchOverview(projectId?: number | null) {
  return request<Api.Stats.Overview>({
    url: '/stats/overview',
    method: 'get',
    params: toQueryParams({ project_id: projectId })
  });
}

/** 新增与完成趋势 */
export function fetchTrend(days = 30, projectId?: number | null) {
  return request<Api.Stats.TrendPoint[]>({
    url: '/stats/trend',
    method: 'get',
    params: toQueryParams({ days, project_id: projectId })
  });
}

/** 成员在办量 */
export function fetchWorkload() {
  return request<Api.Stats.WorkloadItem[]>({ url: '/stats/workload', method: 'get' });
}
