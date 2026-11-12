import { parseFilename, toQueryParams } from '../request/shared';
import { request } from '../request';

/** 报工明细 */
export function fetchWorklogs(filters: Api.Worklog.Filters = {}) {
  return request<Api.Common.PageResult<Api.Worklog.ListItem>>({
    url: '/ledger/worklogs',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 新增报工 */
export function createWorklog(payload: Api.Worklog.CreatePayload) {
  return request<Api.Worklog.ListItem>({ url: '/ledger/worklogs', method: 'post', data: payload });
}

/** 修改报工 */
export function updateWorklog(id: number, payload: Api.Worklog.UpdatePayload) {
  return request<Api.Worklog.ListItem>({ url: `/ledger/worklogs/${id}`, method: 'patch', data: payload });
}

/** 删除报工 */
export function deleteWorklog(id: number) {
  return request<void>({ url: `/ledger/worklogs/${id}`, method: 'delete' });
}

/** 批量删除报工 */
export function batchDeleteWorklogs(payload: Api.Worklog.BatchDeletePayload) {
  return request<Api.Worklog.BatchDeleteResult>({ url: '/ledger/worklogs/batch-delete', method: 'post', data: payload });
}

/** 按月份 / 人 / 项目汇总 */
export function fetchWorklogSummary(filters: Api.Worklog.Filters = {}) {
  return request<Api.Worklog.Summary>({
    url: '/ledger/worklogs/summary',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 生成上报清单 */
export function fetchWorklogReport(filters: Api.Worklog.ReportFilters = {}) {
  return request<Api.Worklog.Report>({
    url: '/ledger/worklogs/report',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 导出报工 Excel，文件名用后端 Content-Disposition 里给的那个 */
export async function exportWorklogs(filters: Api.Worklog.Filters = {}) {
  const { data, error, response } = await request<Blob, 'blob'>({
    url: '/ledger/worklogs/export',
    method: 'get',
    params: toQueryParams(filters),
    responseType: 'blob'
  });

  if (error) {
    return { blob: null, filename: null };
  }

  return {
    blob: data,
    filename: parseFilename(response?.headers?.['content-disposition']) ?? 'worklog.xlsx'
  };
}
