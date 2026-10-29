import { parseFilename, toQueryParams } from '../request/shared';
import { request } from '../request';

/** 记录列表（台账） */
export function fetchItemList(filters: Api.Item.Filters = {}) {
  return request<Api.Common.PageResult<Api.Item.ListItem>>({
    url: '/items',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 记录详情 */
export function fetchItemDetail(id: number) {
  return request<Api.Item.Detail>({ url: `/items/${id}`, method: 'get' });
}

/** 新建记录 */
export function createItem(payload: Api.Item.Payload) {
  return request<Api.Item.Detail>({ url: '/items', method: 'post', data: payload });
}

/** 更新记录 */
export function updateItem(id: number, payload: Partial<Api.Item.Payload>) {
  return request<Api.Item.Detail>({ url: `/items/${id}`, method: 'patch', data: payload });
}

/** 删除记录（进回收站） */
export function deleteItem(id: number) {
  return request<void>({ url: `/items/${id}`, method: 'delete' });
}

/** 从回收站恢复 */
export function restoreItem(id: number) {
  return request<Api.Item.Detail>({ url: `/items/${id}/restore`, method: 'post' });
}

/** 变更状态 */
export function changeItemStatus(id: number, to: Api.Item.Status, note?: string) {
  return request<Api.Item.Detail>({ url: `/items/${id}/status`, method: 'post', data: { to, note } });
}

/** 跟进时间线 */
export function fetchItemLogs(id: number) {
  return request<Api.Item.Log[]>({ url: `/items/${id}/logs`, method: 'get' });
}

/** 追加一条跟进 */
export function createItemLog(id: number, body: string) {
  return request<Api.Item.Log>({ url: `/items/${id}/logs`, method: 'post', data: { body } });
}

/** 看板数据 */
export function fetchBoard(filters: Api.Item.Filters = {}) {
  return request<Api.Item.BoardColumn[]>({ url: '/items/board', method: 'get', params: toQueryParams(filters) });
}

/** 批量改状态 / 改项目 / 改负责人 / 加减标签 */
export function batchUpdateItems(payload: Api.Item.BatchPayload) {
  return request<Api.Item.BatchResult>({ url: '/items/batch', method: 'post', data: payload });
}

/** 批量移入回收站 */
export function batchDeleteItems(payload: Api.Item.BatchDeletePayload) {
  return request<Api.Item.BatchDeleteResult>({ url: '/items/batch-delete', method: 'post', data: payload });
}

/** 从回收站彻底删除记录；不传 ids 时必须显式清空当前数据范围内的回收站 */
export function purgeItems(payload: Api.Item.PurgePayload) {
  return request<Api.Item.PurgeResult>({ url: '/items/purge', method: 'post', data: payload });
}

/** 导出当前筛选结果，文件名用后端 Content-Disposition 里给的那个 */
export async function exportItems(filters: Api.Item.Filters = {}) {
  const { data, error, response } = await request<Blob, 'blob'>({
    url: '/items/export',
    method: 'get',
    params: toQueryParams(filters),
    responseType: 'blob'
  });

  if (error) {
    return { blob: null, filename: null };
  }

  return {
    blob: data,
    filename: parseFilename(response?.headers?.['content-disposition']) ?? 'tracehub.xlsx'
  };
}
