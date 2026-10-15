import { request, requestBlob } from '@/service/request'
import { toQueryParams } from '@/service/request/shared'
import type {
  BoardColumn,
  Item,
  ItemBatchPayload,
  ItemBatchResult,
  ItemDetail,
  ItemFilters,
  ItemPayload,
  PageResult,
  UpdateLog,
} from '@/typings/api'

export function fetchItemList(filters: ItemFilters = {}) {
  return request<PageResult<Item>>({ url: '/items', method: 'get', params: toQueryParams(filters) })
}

export function fetchItemDetail(id: number) {
  return request<ItemDetail>({ url: `/items/${id}`, method: 'get' })
}

export function createItem(payload: ItemPayload) {
  return request<ItemDetail>({ url: '/items', method: 'post', data: payload })
}

export function updateItem(id: number, payload: Partial<ItemPayload>) {
  return request<ItemDetail>({ url: `/items/${id}`, method: 'patch', data: payload })
}

export function deleteItem(id: number) {
  return request<void>({ url: `/items/${id}`, method: 'delete' })
}

export function restoreItem(id: number) {
  return request<ItemDetail>({ url: `/items/${id}/restore`, method: 'post' })
}

export function changeItemStatus(id: number, to: string, note?: string) {
  return request<ItemDetail>({ url: `/items/${id}/status`, method: 'post', data: { to, note } })
}

export function fetchItemLogs(id: number) {
  return request<UpdateLog[]>({ url: `/items/${id}/logs`, method: 'get' })
}

export function createItemLog(id: number, body: string) {
  return request<UpdateLog>({ url: `/items/${id}/logs`, method: 'post', data: { body } })
}

export function fetchBoard(filters: ItemFilters & { group_by?: string } = {}) {
  return request<BoardColumn[]>({ url: '/items/board', method: 'get', params: toQueryParams(filters) })
}

export function batchUpdateItems(payload: ItemBatchPayload) {
  return request<ItemBatchResult>({ url: '/items/batch', method: 'post', data: payload })
}

/** 导出当前筛选结果，直接用后端给的文件名落盘。 */
export async function exportItems(filters: ItemFilters = {}) {
  const { blob, filename } = await requestBlob({
    url: '/items/export',
    method: 'get',
    params: toQueryParams(filters),
  })
  return { blob, filename: filename ?? 'tracehub.csv' }
}
