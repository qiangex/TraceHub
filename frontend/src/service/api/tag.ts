import { request } from '@/service/request'
import type { Tag, TagPayload } from '@/typings/api'

export function fetchTags() {
  return request<Tag[]>({ url: '/tags', method: 'get' })
}

export function createTag(payload: TagPayload & { name: string }) {
  return request<Tag>({ url: '/tags', method: 'post', data: payload })
}

export function updateTag(id: number, payload: TagPayload) {
  return request<Tag>({ url: `/tags/${id}`, method: 'patch', data: payload })
}

export function deleteTag(id: number) {
  return request<void>({ url: `/tags/${id}`, method: 'delete' })
}
