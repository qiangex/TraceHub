/** 今日行动的分诊口径，页面和子组件共用同一份文案与排序规则。 */

export type QueueKind = 'all' | Api.Reminder.Kind;

/** 与后端 reminder_service.STALE_DAYS_DEFAULT 保持一致。 */
export const STALE_DAYS = 14;

export interface QueueFilter {
  key: QueueKind;
  label: string;
  icon: string;
}

export const QUEUE_FILTERS: QueueFilter[] = [
  { key: 'all', label: '全部', icon: 'mdi:format-list-checks' },
  { key: 'overdue', label: '超期', icon: 'mdi:alert-circle-outline' },
  { key: 'due_today', label: '今日到期', icon: 'mdi:calendar-today-outline' },
  { key: 'due_soon', label: '未来 3 天', icon: 'mdi:calendar-arrow-right' },
  { key: 'stale', label: '14 天未更新', icon: 'mdi:clock-alert-outline' }
];

export const KIND_META: Record<Api.Reminder.Kind, { label: string; icon: string }> = {
  overdue: { label: '超期', icon: 'mdi:alert-circle-outline' },
  due_today: { label: '今日', icon: 'mdi:calendar-today-outline' },
  due_soon: { label: '即将', icon: 'mdi:calendar-arrow-right' },
  stale: { label: '停滞', icon: 'mdi:clock-alert-outline' }
};

export function reminderSignal(entry: Api.Reminder.Item): string {
  const prefix = `${entry.item.code} `;

  return entry.title.startsWith(prefix) ? entry.title.slice(prefix.length) : entry.title;
}

export function openCount(summary: Api.Project.Summary): number {
  return summary.total - summary.done - summary.wont_do;
}

export function completionPercent(summary: Api.Project.Summary): number {
  if (!summary.total) return 0;

  return Math.round(((summary.done + summary.wont_do) / summary.total) * 100);
}

/** 风险雷达只收有超期或停滞的项目：超期优先，其次停滞，再按在办量。 */
export function attentionProjects(summaries: Api.Project.Summary[]): Api.Project.Summary[] {
  return [...summaries]
    .filter(summary => summary.overdue > 0 || summary.stale > 0)
    .sort(
      (a, b) =>
        b.overdue - a.overdue ||
        b.stale - a.stale ||
        openCount(b) - openCount(a) ||
        a.name.localeCompare(b.name, 'zh-Hans-CN')
    );
}
