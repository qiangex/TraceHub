/**
 * 预览渲染器分发。
 *
 * 资料库和运维附件的链路不同：资料库由后端返回已转换的预览描述，
 * 附件由浏览器直接解析原始文件。这里只统一“用什么渲染器”的判定，
 * 避免两边各维护一张格式表。
 */

export type PreviewRenderer = 'image' | 'pdf' | 'markdown' | 'text' | 'csv' | 'office';

/** 与后端 OPS_PREVIEW_TYPES 保持一致；后端上传时已按扩展名归一化 MIME。 */
const ATTACHMENT_RENDERERS: Record<string, PreviewRenderer> = {
  'image/png': 'image',
  'image/jpeg': 'image',
  'image/gif': 'image',
  'image/webp': 'image',
  'application/pdf': 'pdf',
  'application/msword': 'office',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'office',
  'application/vnd.ms-excel': 'office',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': 'office',
  'application/vnd.ms-powerpoint': 'office',
  'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'office',
  'text/csv': 'csv',
  'text/plain': 'text',
  'text/markdown': 'markdown'
};

/** 运维附件用哪种渲染器；未登记的类型一律只下载。 */
export function attachmentRenderer(contentType?: string | null): PreviewRenderer | null {
  const normalized = (contentType ?? '').split(';', 1)[0].trim().toLowerCase();
  return ATTACHMENT_RENDERERS[normalized] ?? null;
}

/** 只允许明确安全的类型在浏览器内预览。 */
export function isPreviewableAttachment(contentType?: string | null): boolean {
  return attachmentRenderer(contentType) !== null;
}
