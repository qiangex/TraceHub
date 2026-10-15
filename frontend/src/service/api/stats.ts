import { request } from '@/service/request'
import { toQueryParams } from '@/service/request/shared'
import type { Overview, TrendPoint, WorkloadItem } from '@/typings/api'

export function fetchOverview(projectId?: number | null) {
  return request<Overview>({
    url: '/stats/overview',
    method: 'get',
    params: toQueryParams({ project_id: projectId }),
  })
}

export function fetchTrend(days = 30, projectId?: number | null) {
  return request<TrendPoint[]>({
    url: '/stats/trend',
    method: 'get',
    params: toQueryParams({ days, project_id: projectId }),
  })
}

export function fetchWorkload() {
  return request<WorkloadItem[]>({ url: '/stats/workload', method: 'get' })
}
