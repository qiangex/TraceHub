/**
 * 项目汇总的共用度量口径。
 *
 * 项目页、今日行动和项目卡片都消费同一份后端汇总，未闭环与闭环进度必须
 * 从同一个公式推导，避免不同页面各自计算后出现口径漂移。
 */

/** 未闭环 = 总数 - 已完成 - 不做，与后端 project.list_project_summaries 保持一个口径。 */
export function openCount(summary: Api.Project.Summary): number {
  return summary.total - summary.done - summary.wont_do;
}

/** 已闭环包含完成与不做，和台账的“已结束”口径一致。 */
export function closedCount(summary: Api.Project.Summary): number {
  return summary.done + summary.wont_do;
}

/** 已结束占全部记录的比例，0–1。 */
export function closedRatio(summary: Api.Project.Summary): number {
  return summary.total ? closedCount(summary) / summary.total : 0;
}

/** 闭环进度百分比，供进度条和概览文案直接使用。 */
export function completionPercent(summary: Api.Project.Summary): number {
  return Math.round(closedRatio(summary) * 100);
}
