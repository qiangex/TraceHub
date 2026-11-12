import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { ITEM_OPEN_STATUSES } from '@/constants/item';
import { closedCount, completionPercent, openCount } from '@/utils/project';
import { riskOf } from './project-metrics';
import { projectStatusOf } from './project-status';

/**
 * 项目卡片和紧凑表格共用的展示状态。
 *
 * 两个组件只是布局不同，项目健康度、闭环进度、台账入口和操作菜单应当
 * 使用同一套判断；具体渲染仍留在各自组件里。
 */
export function useProjectView(
  summary: () => Api.Project.Summary,
  project: () => Api.Project.ListItem | null,
  canEdit: () => boolean,
  canRemove: () => boolean
) {
  const risk = computed(() => riskOf(summary()));
  const open = computed(() => openCount(summary()));
  const closed = computed(() => closedCount(summary()));
  const completion = computed(() => completionPercent(summary()));
  const archived = computed(() => projectStatusOf(project()?.status) === 'archived');
  const isGhost = computed(() => !project());

  const itemsLink = computed(() => ({
    name: 'ledger_items',
    query: {
      project_id: project()?.id ?? 0,
      ...(open.value > 0 ? { status: ITEM_OPEN_STATUSES } : {})
    }
  }));

  const health = computed(() => {
    if (archived.value) return { label: '项目已归档', icon: 'mdi:archive-outline' };
    if (risk.value === 'idle') return { label: '等待录入', icon: 'mdi:folder-open-outline' };
    if (risk.value === 'done') return { label: '已全部结束', icon: 'mdi:check-decagram-outline' };

    return { label: '推进正常', icon: 'mdi:pulse' };
  });

  const menuOptions = computed<DropdownOption[]>(() => {
    const options: DropdownOption[] = [];

    if (canEdit()) {
      options.push({
        label: archived.value ? '恢复项目' : '归档项目',
        key: 'toggleStatus'
      });
    }

    if (canRemove()) {
      options.push({
        label: '删除项目',
        key: 'remove'
      });
    }

    return options;
  });

  return {
    risk,
    open,
    closed,
    completion,
    archived,
    isGhost,
    itemsLink,
    health,
    menuOptions
  };
}
