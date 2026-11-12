import type { OptionMeta } from '@/utils/option';

/**
 * 记录（Item）的业务字典。
 *
 * 类型、状态、优先级、跟进类别这些取值同时出现在表格、标签、筛选和导出里，
 * 取值与展示口径只在这里定义一份，页面不要各写各的。
 */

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

export const ITEM_PRIORITIES: OptionMeta<Api.Item.Priority>[] = [
  { value: 'high', label: '高', color: '#dc2626' },
  { value: 'medium', label: '中', color: '#b45309' },
  { value: 'low', label: '低', color: '#64748b' }
];

export const ITEM_LOG_KINDS: Record<Api.Item.LogKind, string> = {
  comment: '留言',
  status_change: '状态变更',
  field_change: '字段更新',
  system: '系统'
};

/** AI 解析来源的统一文案。 */
export const AI_SOURCE_LABELS: Record<string, string> = {
  rule: '规则解析',
  llm: '大模型解析',
  rule_llm_failed: '规则解析（大模型失败）'
};

/** 规则解析命中字段的统一文案。 */
export const AI_SIGNAL_LABELS: Record<string, string> = {
  type: '记录类型',
  priority: '优先级',
  due_date: '截止日期',
  project: '项目',
  assignee: '负责人',
  tags: '标签',
  llm: '大模型'
};

/** 未闭环状态：超期、提醒、待办都按这个集合判断。 */
export const ITEM_OPEN_STATUSES: Api.Item.Status[] = ['pending', 'in_progress', 'on_hold'];

/** 已结束状态：不再算超期，也不再出现在待办里。 */
export const ITEM_CLOSED_STATUSES: Api.Item.Status[] = ['done', 'wont_do'];
