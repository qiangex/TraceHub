export type ImportTaskStatusType = 'default' | 'info' | 'success' | 'warning' | 'error';

export const IMPORT_TASK_STATUS_TYPES: Record<Api.LibraryImportTask.Status, ImportTaskStatusType> = {
  queued: 'default',
  parsing: 'info',
  awaiting_confirmation: 'warning',
  committing: 'info',
  completed: 'success',
  failed: 'error'
};

export const IMPORT_TASK_ACTION_LABELS: Record<Api.LibraryImportTask.Status, string> = {
  queued: '查看进度',
  parsing: '查看进度',
  awaiting_confirmation: '核对草稿',
  committing: '查看进度',
  completed: '查看记录',
  failed: '查看原因'
};

export const IMPORT_TASK_RUNNING_STATUSES: Api.LibraryImportTask.Status[] = [
  'queued',
  'parsing',
  'committing'
];
