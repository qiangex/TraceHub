import { request } from '@/service/request'
import type { Attachment } from '@/typings/api'

export function fetchAttachments(itemId: number) {
  return request<Attachment[]>({ url: `/items/${itemId}/attachments`, method: 'get' })
}

export function uploadAttachment(itemId: number, file: File) {
  const form = new FormData()
  form.append('file', file)
  return request<Attachment>({ url: `/items/${itemId}/attachments`, method: 'post', data: form })
}

export function deleteAttachment(id: number) {
  return request<void>({ url: `/attachments/${id}`, method: 'delete' })
}
