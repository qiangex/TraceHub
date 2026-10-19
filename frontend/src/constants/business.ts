/**
 * TraceHub 的业务字典。
 *
 * 类型、状态、优先级、跟进类别这些取值同时出现在表格、标签、筛选和导出里，
 * 取值与展示口径只在这里定义一份，页面不要各写各的。
 */
export interface OptionMeta<T extends string> {
  value: T;
  label: string;
  color: string;
}

export const ITEM_TYPES: OptionMeta<Api.Item.Type>[] = [
  { value: 'requirement', label: '需求', color: '#2563eb' },
  { value: 'issue', label: '整改问题', color: '#ea580c' },
  { value: 'followup', label: '待跟进', color: '#0891b2' }
];

export const ITEM_STATUSES: OptionMeta<Api.Item.Status>[] = [
  { value: 'pending', label: '待处理', color: '#64748b' },
  { value: 'in_progress', label: '处理中', color: '#2563eb' },
  { value: 'done', label: '已完成', color: '#15803d' },
  { value: 'on_hold', label: '挂起', color: '#b45309' },
  { value: 'wont_do', label: '不做', color: '#94a3b8' }
];

/** Naive 选择器用的 { label, value } 选项 */
export const ITEM_TYPE_OPTIONS = ITEM_TYPES.map(({ label, value }) => ({ label, value }));
export const ITEM_STATUS_OPTIONS = ITEM_STATUSES.map(({ label, value }) => ({ label, value }));

export const PRIORITIES: OptionMeta<Api.Item.Priority>[] = [
  { value: 'high', label: '高', color: '#dc2626' },
  { value: 'medium', label: '中', color: '#b45309' },
  { value: 'low', label: '低', color: '#64748b' }
];

/** 成员角色，取值与后端 UserRole 一致。 */
export const USER_ROLES: OptionMeta<Api.User.Role>[] = [
  { value: 'admin', label: '管理员', color: '#2563eb' },
  { value: 'member', label: '成员', color: '#0891b2' },
  { value: 'viewer', label: '只读', color: '#64748b' }
];

export const LOG_KINDS: Record<Api.Item.LogKind, string> = {
  comment: '留言',
  status_change: '状态变更',
  field_change: '字段更新',
  system: '系统',
  external: '外部同步'
};

/** 未闭环状态：超期、提醒、待办都按这个集合判断。 */
export const OPEN_STATUSES: Api.Item.Status[] = ['pending', 'in_progress', 'on_hold'];

/** 已结束状态：不再算超期，也不再出现在待办里。 */
export const CLOSED_STATUSES: Api.Item.Status[] = ['done', 'wont_do'];

export function labelOf<T extends string>(
  list: { value: T; label: string }[],
  value: T | null | undefined,
  fallback = '-'
): string {
  return list.find(entry => entry.value === value)?.label ?? fallback;
}

export function colorOf<T extends string>(
  list: { value: T; color: string }[],
  value: T | null | undefined,
  fallback = '#6b7280'
): string {
  return list.find(entry => entry.value === value)?.color ?? fallback;
}
