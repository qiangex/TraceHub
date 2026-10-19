import { request } from '../request';

/** 附件列表 */
export function fetchAttachments(itemId: number) {
  return request<Api.Attachment.ListItem[]>({ url: `/items/${itemId}/attachments`, method: 'get' });
}

/** 上传附件 */
export function uploadAttachment(itemId: number, file: File) {
  const form = new FormData();
  form.append('file', file);

  return request<Api.Attachment.ListItem>({
    url: `/items/${itemId}/attachments`,
    method: 'post',
    data: form,
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

/** 删除附件 */
export function deleteAttachment(id: number) {
  return request<void>({ url: `/attachments/${id}`, method: 'delete' });
}
