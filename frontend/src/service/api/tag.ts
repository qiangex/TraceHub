import { request } from '../request';

/** 标签列表 */
export function fetchTags() {
  return request<Api.Tag.ListItem[]>({ url: '/tags', method: 'get' });
}

/** 新建标签 */
export function createTag(payload: Api.Tag.Payload & { name: string }) {
  return request<Api.Tag.ListItem>({ url: '/tags', method: 'post', data: payload });
}

/** 更新标签 */
export function updateTag(id: number, payload: Api.Tag.Payload) {
  return request<Api.Tag.ListItem>({ url: `/tags/${id}`, method: 'patch', data: payload });
}

/** 删除标签 */
export function deleteTag(id: number) {
  return request<void>({ url: `/tags/${id}`, method: 'delete' });
}
