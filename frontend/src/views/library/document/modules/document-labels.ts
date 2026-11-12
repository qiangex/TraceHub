export const VERSION_STATUS_LABELS: Record<string, string> = {
  processing: '处理中',
  ready: '可用',
  failed: '处理失败'
};

export const OCR_STATUS_LABELS: Record<string, string> = {
  pending: '等待识别',
  done: '已完成',
  failed: '识别失败',
  unavailable: '服务不可用',
  not_needed: '无需识别'
};

export const INDEX_STATUS_LABELS: Record<string, string> = {
  pending: '等待索引',
  lexical: '关键词索引',
  semantic: '语义索引',
  failed: '索引失败'
};

export const EVENT_LABELS: Record<string, string> = {
  version: '新增版本',
  auto_merge: '自动归并',
  update: '资料更新',
  delete: '移入回收站',
  restore: '恢复资料',
  set_current: '切换当前版本',
  split_in: '拆分生成',
  split_out: '拆出版本',
  merge_in: '并入资料',
  reprocess: '重新处理',
  import: '导入台账'
};

export function versionStatusType(status: string): 'default' | 'info' | 'success' | 'error' {
  if (status === 'ready') return 'success';
  if (status === 'failed') return 'error';
  if (status === 'processing') return 'info';
  return 'default';
}
