import { ITEM_STATUSES } from '@/constants/item';
import { openCount } from '@/utils/project';

/** 项目页特有的风险判断、状态构成和排序权重。 */

export interface StatusSlice {
  status: Api.Item.Status;
  label: string;
  color: string;
  count: number;
}

/**
 * 一条汇总拆成状态构成，只保留有记录的状态；顺序和配色跟着 ITEM_STATUSES 走。
 * 色块只有几像素粗，直接用原色才清楚 —— 调淡是"大面积铺色发闷"的错误解法。
 */
export function statusSlices(summary: Api.Project.Summary): StatusSlice[] {
  const counts: Record<Api.Item.Status, number> = {
    pending: summary.pending,
    in_progress: summary.in_progress,
    done: summary.done,
    on_hold: summary.on_hold,
    wont_do: summary.wont_do
  };

  return ITEM_STATUSES.filter(entry => counts[entry.value] > 0).map(entry => ({
    status: entry.value,
    label: entry.label,
    color: entry.color,
    count: counts[entry.value]
  }));
}

export type ProjectRisk = 'danger' | 'warn' | 'steady' | 'done' | 'idle';

/** 判定顺序即优先级：先看超期，再看停滞，最后才看有没有未闭环。 */
export function riskOf(summary: Api.Project.Summary): ProjectRisk {
  if (summary.overdue > 0) return 'danger';
  if (summary.stale > 0) return 'warn';
  if (openCount(summary) > 0) return 'steady';
  if (summary.total > 0) return 'done';

  return 'idle';
}

/** 风险等级对应的文案和排序权重。 */
export const RISK_META: Record<
  ProjectRisk,
  { label: string; rank: number }
> = {
  danger: { label: '有超期', rank: 4 },
  warn: { label: '有停滞', rank: 3 },
  steady: { label: '推进中', rank: 2 },
  done: { label: '已收口', rank: 1 },
  idle: { label: '空项目', rank: 0 }
};
