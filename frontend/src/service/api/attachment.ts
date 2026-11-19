import { parseFilename } from '../request/shared';
import { request } from '../request';

/** 上传附件 */
export function uploadAttachment(itemId: number, file: File) {
  const form = new FormData();
  form.append('file', file);

  return request<Api.Attachment.ListItem>({
    url: `/ledger/items/${itemId}/attachments`,
    method: 'post',
    data: form,
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

/** 删除附件 */
export function deleteAttachment(id: number) {
  return request<void>({ url: `/ledger/attachments/${id}`, method: 'delete' });
}

/** 读取已鉴权的附件预览 */
export function fetchAttachmentPreview(id: number) {
  return request<Blob, 'blob'>({
    url: `/ledger/attachments/${id}/preview`,
    method: 'get',
    responseType: 'blob'
  });
}

/** 下载附件；走统一请求实例以携带登录态。 */
export async function downloadAttachment(id: number) {
  const { data, error, response } = await request<Blob, 'blob'>({
    url: `/ledger/attachments/${id}/download`,
    method: 'get',
    responseType: 'blob'
  });

  if (error) {
    return { blob: null, filename: null };
  }

  return {
    blob: data,
    filename: parseFilename(response?.headers?.['content-disposition']) ?? 'attachment'
  };
}
