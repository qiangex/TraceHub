import { ITEM_STATUSES } from '@/constants/business';

/**
 * 项目页的度量口径：总览面板和每张项目卡都要用这几个数，
 * 各算各的迟早会漂，所以只写在这里。
 */

/** 未闭环 = 总数 - 已完成 - 不做，与后端 stats_service.project_summaries 保持一个口径。 */
export function openCount(summary: Api.Project.Summary) {
  return summary.total - summary.done - summary.wont_do;
}

export interface StatusSlice {
  status: Api.Item.Status;
  label: string;
  color: string;
  /** 构成条轨道的同色淡底 */
  track: string;
  count: number;
  /** 占全部记录的比例，0–1 */
  ratio: number;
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
  const total = summary.total || 1;

  return ITEM_STATUSES.filter(entry => counts[entry.value] > 0).map(entry => ({
    status: entry.value,
    label: entry.label,
    color: entry.color,
    track: `${entry.color}22`,
    count: counts[entry.value],
    ratio: counts[entry.value] / total
  }));
}

/** 把多个项目的汇总并成一条，用于页面顶部的整体构成。 */
export function mergeSummaries(list: Api.Project.Summary[]): Api.Project.Summary {
  const merged: Api.Project.Summary = {
    project_id: 0,
    name: '全部',
    total: 0,
    pending: 0,
    in_progress: 0,
    done: 0,
    on_hold: 0,
    wont_do: 0,
    overdue: 0,
    stale: 0
  };

  list.forEach(entry => {
    merged.total += entry.total;
    merged.pending += entry.pending;
    merged.in_progress += entry.in_progress;
    merged.done += entry.done;
    merged.on_hold += entry.on_hold;
    merged.wont_do += entry.wont_do;
    merged.overdue += entry.overdue;
    merged.stale += entry.stale;
  });

  return merged;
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

/**
 * 风险等级对应的文案、色带类名、仪表弧色和排序权重。
 * 类名写全字面量 UnoCSS 才扫得到；弧色用语义变量，深浅色不用改代码。
 */
export const RISK_META: Record<
  ProjectRisk,
  { label: string; rail: string; text: string; arc: string; rank: number }
> = {
  danger: { label: '有超期', rail: 'bg-danger', text: 'text-danger', arc: 'var(--th-danger)', rank: 4 },
  warn: { label: '有停滞', rail: 'bg-warn', text: 'text-warn', arc: 'var(--th-warn)', rank: 3 },
  steady: { label: '推进中', rail: 'bg-primary', text: 'text-primary', arc: 'rgb(var(--primary-color))', rank: 2 },
  done: { label: '已收口', rail: 'bg-ok', text: 'text-ok', arc: 'var(--th-ok)', rank: 1 },
  idle: { label: '空项目', rail: 'bg-line-strong', text: 'text-muted', arc: 'var(--th-line-strong)', rank: 0 }
};

/** 未闭环占全部记录的比例，0–1。 */
export function openRatio(summary: Api.Project.Summary) {
  return summary.total ? openCount(summary) / summary.total : 0;
}

/**
 * 环形仪表的 conic-gradient：一段弧表示"还剩多少没闭环"，颜色跟风险等级走。
 * 之前每个状态一个颜色，小尺寸下糊成一团像加载图标；单色弧 + 细构成条才分得出主次。
 */
export function gaugeGradient(summary: Api.Project.Summary, arc: string): string {
  const track = 'var(--th-line)';
  const percent = Math.round(openRatio(summary) * 100);

  if (percent <= 0) return `conic-gradient(${track} 0deg 360deg)`;
  if (percent >= 100) return `conic-gradient(${arc} 0deg 360deg)`;

  return `conic-gradient(${arc} 0% ${percent}%, ${track} ${percent}% 100%)`;
}
