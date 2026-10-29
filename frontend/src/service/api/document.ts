import { toQueryParams } from '../request/shared';
import { request } from '../request';

/** 上传前读取大模型能力、文件大小和格式限制 */
export function fetchDocumentOptions() {
  return request<Api.Document.Options>({ url: '/documents/options', method: 'get' });
}

/** 上传文档并解析成记录草稿（只出草稿，不入库） */
export function parseDocument(file: File, options: { projectId?: number | null; mode?: Api.Document.Mode } = {}) {
  const form = new FormData();
  form.append('file', file);

  return request<Api.Document.ParseResult>({
    url: '/documents/parse',
    method: 'post',
    data: form,
    // 长文档最多分 5 段串行调用，并给限流退避和单段超时留足总时间。
    timeout: 240000,
    headers: { 'Content-Type': 'multipart/form-data' },
    params: toQueryParams({ project_id: options.projectId, mode: options.mode })
  });
}

/** 确认草稿并生成记录 */
export function commitDocument(payload: Api.Document.CommitPayload) {
  return request<Api.Document.CommitResult>({ url: '/documents/commit', method: 'post', data: payload });
}
