import { request } from '../request';

/** 标签列表 */
export function fetchTags() {
  return request<Api.Tag.ListItem[]>({ url: '/ledger/tags', method: 'get' });
}

/** 新建标签 */
export function createTag(payload: Api.Tag.CreatePayload) {
  return request<Api.Tag.ListItem>({ url: '/ledger/tags', method: 'post', data: payload });
}

/** 更新标签 */
export function updateTag(id: number, payload: Api.Tag.UpdatePayload) {
  return request<Api.Tag.ListItem>({ url: `/ledger/tags/${id}`, method: 'patch', data: payload });
}

/** 删除标签 */
export function deleteTag(id: number) {
  return request<void>({ url: `/ledger/tags/${id}`, method: 'delete' });
}
