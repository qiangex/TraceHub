import { request } from '../request';
import { parseFilename, toQueryParams } from '../request/shared';

/** 资料列表 */
export function fetchLibraryDocuments(filters: Api.Library.Filters = {}) {
  return request<Api.Common.PageResult<Api.Library.Document>>({
    url: '/library/documents',
    method: 'get',
    params: toQueryParams(filters)
  });
}

/** 资料详情 */
export function fetchLibraryDocumentDetail(id: number, includeDeleted = false) {
  return request<Api.Library.Detail>({
    url: `/library/documents/${id}`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 单个文件上传；多文件由页面逐文件调用，失败可以单独重试 */
export function uploadLibraryFile(options: Api.Library.UploadOptions) {
  const form = new FormData();
  form.append('file', options.file);
  form.append('category', options.category ?? 'other');

  if (options.projectId) form.append('project_id', String(options.projectId));
  if (options.title) form.append('title', options.title);
  if (options.batchId) form.append('batch_id', options.batchId);
  if (options.versionNote) form.append('version_note', options.versionNote);

  return request<Api.Library.UploadResult>({
    url: '/library/uploads',
    method: 'post',
    data: form,
    timeout: 120000,
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

/** 查询批量上传的暂存状态 */
export function fetchLibraryUploads(batchId: string) {
  return request<Api.Library.UploadDraft[]>({
    url: '/library/uploads',
    method: 'get',
    params: toQueryParams({ batch_id: batchId })
  });
}

/** 查询当前数据范围内仍在处理或等待确认的上传 */
export function fetchPendingLibraryUploads() {
  return request<Api.Library.UploadDraft[]>({
    url: '/library/uploads',
    method: 'get',
    params: toQueryParams({ pending_only: true })
  });
}

/** 确认自动归并或拆分为独立资料 */
export function resolveLibraryUpload(id: number, payload: Api.Library.ResolvePayload) {
  return request<Api.Library.Document | null>({
    url: `/library/uploads/${id}/resolve`,
    method: 'post',
    data: payload
  });
}

/** 更新资料元数据 */
export function updateLibraryDocument(id: number, payload: Api.Library.UpdatePayload) {
  return request<Api.Library.Detail>({
    url: `/library/documents/${id}`,
    method: 'patch',
    data: payload
  });
}

/** 资料移入回收站 */
export function deleteLibraryDocument(id: number) {
  return request<{ detail: string }>({ url: `/library/documents/${id}`, method: 'delete' });
}

/** 从回收站恢复资料 */
export function restoreLibraryDocument(id: number) {
  return request<Api.Library.Detail>({ url: `/library/documents/${id}/restore`, method: 'post' });
}

/** 上传指定资料的新版本 */
export function uploadLibraryVersion(documentId: number, options: Api.Library.VersionUploadOptions) {
  const form = new FormData();
  form.append('file', options.file);

  if (options.batchId) form.append('batch_id', options.batchId);
  if (options.versionNote) form.append('version_note', options.versionNote);

  return request<Api.Library.UploadResult>({
    url: `/library/documents/${documentId}/versions`,
    method: 'post',
    data: form,
    timeout: 120000,
    headers: { 'Content-Type': 'multipart/form-data' }
  });
}

/** 资料版本历史 */
export function fetchLibraryVersions(documentId: number) {
  return request<Api.Library.Version[]>({
    url: `/library/documents/${documentId}/versions`,
    method: 'get'
  });
}

/** 扫描已归档资料中的疑似版本 */
export function fetchLibraryVersionCandidates(documentId: number) {
  return request<Api.Library.VersionCandidate[]>({
    url: `/library/documents/${documentId}/version-candidates`,
    method: 'get',
    timeout: 120000
  });
}

/** 把当前资料整体并入另一份资料 */
export function mergeLibraryDocument(documentId: number, targetDocumentId: number) {
  return request<Api.Library.Detail>({
    url: `/library/documents/${documentId}/merge-into/${targetDocumentId}`,
    method: 'post'
  });
}

/** 将历史版本设为当前版本 */
export function setCurrentLibraryVersion(documentId: number, versionId: number) {
  return request<Api.Library.Detail>({
    url: `/library/documents/${documentId}/versions/${versionId}/set-current`,
    method: 'post'
  });
}

/** 重新执行转换、OCR 和索引 */
export function reprocessLibraryVersion(documentId: number, versionId: number) {
  return request<{ detail: string }>({
    url: `/library/documents/${documentId}/versions/${versionId}/reprocess`,
    method: 'post'
  });
}

/** 把误归并的版本拆成独立资料 */
export function splitLibraryVersion(documentId: number, versionId: number) {
  return request<Api.Library.Detail>({
    url: `/library/documents/${documentId}/versions/${versionId}/split`,
    method: 'post'
  });
}

/** 资料预览描述 */
export function fetchLibraryPreview(documentId: number, versionId?: number | null) {
  return request<Api.Library.Preview>({
    url: `/library/documents/${documentId}/preview`,
    method: 'get',
    params: toQueryParams({ version_id: versionId })
  });
}

/** 读取已鉴权的 PDF 预览 */
export function fetchLibraryPreviewFile(versionId: number) {
  return request<Blob, 'blob'>({
    url: `/library/versions/${versionId}/preview-file`,
    method: 'get',
    responseType: 'blob'
  });
}

/** 下载原文件 */
export async function downloadLibraryVersion(versionId: number) {
  const result = await request<Blob, 'blob'>({
    url: `/library/versions/${versionId}/download`,
    method: 'get',
    responseType: 'blob'
  });

  if (result.error) return result;

  const filename =
    parseFilename(result.response?.headers?.['content-disposition']) ?? `library-${versionId}`;
  const url = URL.createObjectURL(result.data);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);

  return result;
}

/** 记录详情的依据资料 */
export function fetchItemLibraryLinks(itemId: number) {
  return request<Api.Library.Link[]>({ url: `/library/items/${itemId}/links`, method: 'get' });
}

/** 资料详情里被哪些台账记录引用 */
export function fetchLibraryDocumentLinks(documentId: number, includeDeleted = false) {
  return request<Api.Library.Link[]>({
    url: `/library/documents/${documentId}/links`,
    method: 'get',
    params: toQueryParams({ include_deleted: includeDeleted || undefined })
  });
}

/** 给记录关联一份资料版本 */
export function createLibraryLink(documentId: number, payload: Api.Library.LinkCreatePayload) {
  return request<Api.Library.Link>({
    url: `/library/documents/${documentId}/links`,
    method: 'post',
    data: payload
  });
}

/** 解除资料与记录的关联 */
export function deleteLibraryLink(id: number) {
  return request<{ detail: string }>({ url: `/library/links/${id}`, method: 'delete' });
}
