import { computed, onScopeDispose, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { ITEM_CLOSED_STATUSES, ITEM_STATUSES } from '@/constants/item';
import { downloadBlob } from '@/utils/common';
import { labelOf } from '@/utils/option';
import {
  batchDeleteItems,
  batchUpdateItems,
  changeItemStatus,
  deleteItem,
  exportItems,
  purgeItems,
  restoreItem
} from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { LedgerView } from '@/enum';
import { useQueryWriter } from '@/hooks/common/route-query';

/** 台账筛选面板上的条件（其余维度靠快捷视图和外部链接带进来）。 */
export interface LedgerFilterState {
  keyword: string;
  project_id: number | null;
  type: Api.Item.Type[];
  status: Api.Item.Status[];
  priority: Api.Item.Priority[];
  assignee_id: number | null;
  sort: string;
}

const VIEW_LABELS: Record<LedgerView, { label: string; hint: string }> = {
  [LedgerView.All]: { label: '全部记录', hint: '所有未删除的记录' },
  [LedgerView.Mine]: { label: '我负责的', hint: '指派给我的全部记录' },
  [LedgerView.Overdue]: { label: '已超期', hint: '过了截止日期还没结束' },
  [LedgerView.Trash]: { label: '回收站', hint: '已删除，可恢复' }
};

const QUICK_VIEWS = Object.entries(VIEW_LABELS).map(([key, meta]) => ({ key: key as LedgerView, ...meta }));

/**
 * 记录台账的业务逻辑：筛选条件、查询参数、导出、批量修改与批量删除。
 *
 * 页面只负责画表格，状态和副作用都收在这里，
 * 这样"链接带参数进来"和"用户在面板上改条件"两条路径共用同一份查询构造逻辑。
 *
 * @param reload 重新查询台账（由页面提供，通常是表格的 getDataByPage(1)）
 */
export function useLedger(reload: () => Promise<void>) {
  const route = useRoute();
  const router = useRouter();
  const authStore = useAuthStore();
  const writeQuery = useQueryWriter();
  let appliedQuerySnapshot = JSON.stringify(route.query);

  const quickView = ref<LedgerView>(LedgerView.All);
  const batchDeleting = ref(false);
  const purging = ref(false);
  /** 外部链接带入的时间和风险条件，与列表及导出共用。 */
  const extraRange = ref<Api.Item.Filters>({});

  const filters = reactive<LedgerFilterState>({
    keyword: '',
    project_id: null,
    type: [],
    status: [],
    priority: [],
    assignee_id: null,
    sort: '-updated_at'
  });

  /** 当前口径的一句话解释，放在视图切换旁边 */
  const activeViewHint = computed(() => VIEW_LABELS[quickView.value].hint);

  /** 当前生效的查询条件：列表、导出、批量之后刷新都用同一份。 */
  function buildParams(): Api.Item.Filters {
    const params: Api.Item.Filters = {
      ...extraRange.value,
      keyword: filters.keyword || undefined,
      project_id: filters.project_id,
      type: filters.type.length ? filters.type : undefined,
      status: filters.status.length ? filters.status : undefined,
      priority: filters.priority.length ? filters.priority : undefined,
      assignee_id: filters.assignee_id,
      sort: filters.sort
    };

    if (quickView.value === LedgerView.Mine) params.assignee_id = Number(authStore.userInfo.userId) || null;
    if (quickView.value === LedgerView.Overdue) params.overdue_only = true;
    if (quickView.value === LedgerView.Trash) params.deleted = true;

    return params;
  }

  /** 额外条件不在面板里，但必须让人看得见，否则"为什么少了几条"没法解释。 */
  const extraRangeLabels = computed(() => {
    const range = extraRange.value;
    const lines: string[] = [];
    const pair = (from?: string | null, to?: string | null) => `${from ?? '不限'} ~ ${to ?? '不限'}`;

    if (range.created_after || range.created_before) {
      lines.push(`提出时间 ${pair(range.created_after, range.created_before)}`);
    }
    if (range.completed_after || range.completed_before) {
      lines.push(`完成时间 ${pair(range.completed_after, range.completed_before)}`);
    }
    if (range.due_after || range.due_before) lines.push(`截止日期 ${pair(range.due_after, range.due_before)}`);
    if (range.stale_only) lines.push('只看长期无更新');
    if (range.reporter_id) lines.push(`提出人 #${range.reporter_id}`);
    if (range.tag_id) lines.push(`标签 #${range.tag_id}`);

    return lines;
  });

  const hasFilters = computed(
    () =>
      Boolean(
        filters.keyword ||
          filters.project_id !== null ||
          filters.type.length ||
          filters.status.length ||
          filters.assignee_id !== null
      ) ||
      filters.priority.length > 0 ||
      Object.values(extraRange.value).some(value => value !== null && value !== undefined)
  );

  /** 把 URL 上的筛选条件搬进状态。外部链接（问答、周报、今日行动）都走这里。 */
  function applyQuery() {
    const query = route.query;
    const readString = (key: string) => (typeof query[key] === 'string' ? (query[key] as string) : null);
    const readArray = <T extends string>(key: string): T[] => {
      const value = query[key];
      if (typeof value === 'string') return [value as T];
      if (Array.isArray(value)) return value.filter((entry): entry is string => typeof entry === 'string') as T[];

      return [];
    };

    filters.keyword = readString('keyword') ?? '';
    filters.project_id = readString('project_id') ? Number(query.project_id) : null;
    filters.type = readArray<Api.Item.Type>('type');
    filters.status = readArray<Api.Item.Status>('status');
    filters.priority = readArray<Api.Item.Priority>('priority');
    filters.assignee_id = readString('assignee_id') ? Number(query.assignee_id) : null;
    filters.sort = readString('sort') ?? '-updated_at';

    const view = readString('view');
    if (view === LedgerView.Mine || view === LedgerView.Overdue || view === LedgerView.Trash) {
      quickView.value = view;
    } else if (query.overdue_only === '1' || query.overdue_only === 'true') {
      quickView.value = LedgerView.Overdue;
    } else {
      quickView.value = LedgerView.All;
    }

    if (quickView.value === LedgerView.Mine) filters.assignee_id = null;

    extraRange.value = {
      due_after: readString('due_after'),
      due_before: readString('due_before'),
      created_after: readString('created_after'),
      created_before: readString('created_before'),
      completed_after: readString('completed_after'),
      completed_before: readString('completed_before'),
      stale_only: query.stale_only === '1' || query.stale_only === 'true' || undefined,
      reporter_id: readString('reporter_id') ? Number(query.reporter_id) : null,
      tag_id: readString('tag_id') ? Number(query.tag_id) : null
    };
    appliedQuerySnapshot = JSON.stringify(route.query);
  }

  /** 改快捷视图只是改条件，同时把视图写进地址栏；重新查库由统一的 watcher 负责。 */
  function switchView(view: LedgerView) {
    quickView.value = view;
    filters.assignee_id = null;
    filters.status = [];

    const nextQuery = writeQuery({
      view: view === LedgerView.All ? undefined : view,
      assignee_id: undefined,
      status: undefined,
      overdue_only: undefined
    });
    appliedQuerySnapshot = JSON.stringify(nextQuery);
  }

  function resetFilters() {
    filters.keyword = '';
    filters.project_id = null;
    filters.type = [];
    filters.status = [];
    filters.priority = [];
    filters.assignee_id = null;
    filters.sort = '-updated_at';
    quickView.value = LedgerView.All;
    extraRange.value = {};
    void router.replace({ name: 'ledger_items', query: {} });
  }

  async function exportExcel() {
    const { blob, filename } = await exportItems(buildParams());

    if (!blob) return;

    downloadBlob(blob, filename ?? 'tracehub.xlsx');
    window.$message?.success('已导出 Excel');
  }

  async function applyStatus(item: Api.Item.ListItem, status: Api.Item.Status) {
    const { error } = await changeItemStatus(item.id, status);

    if (error) return;

    window.$message?.success('状态已更新');
    await reload();
  }

  function changeStatus(item: Api.Item.ListItem, status: Api.Item.Status) {
    if (item.status === status) return;

    const closes = ITEM_CLOSED_STATUSES.includes(status);
    const reopens = ITEM_CLOSED_STATUSES.includes(item.status);

    if (!closes && !reopens) {
      void applyStatus(item, status);
      return;
    }

    const fromLabel = labelOf(ITEM_STATUSES, item.status);
    const toLabel = labelOf(ITEM_STATUSES, status);

    window.$dialog?.warning({
      title: closes ? '确认结束记录' : '确认重新打开记录',
      content: closes
        ? `确认将 ${item.code}「${item.title}」标记为「${toLabel}」？结束后不再计入未闭环和超期。`
        : `确认将 ${item.code}「${item.title}」从「${fromLabel}」改为「${toLabel}」？该记录会重新计入未闭环。`,
      positiveText: closes ? '确认结束' : '确认重新打开',
      negativeText: '取消',
      onPositiveClick: async () => {
        await applyStatus(item, status);
      }
    });
  }

  function removeItem(item: Api.Item.ListItem) {
    window.$dialog?.warning({
      title: '删除记录',
      content: `确认删除 ${item.code}「${item.title}」？可以稍后从回收站恢复。`,
      positiveText: '删除',
      negativeText: '取消',
      onPositiveClick: async () => {
        const { error } = await deleteItem(item.id);

        if (error) return;

        window.$message?.success('已移入回收站');
        await reload();
      }
    });
  }

  function removeSelected(ids: number[]) {
    if (!ids.length || batchDeleting.value) return;

    const targetIds = [...ids];

    window.$dialog?.warning({
      title: '批量删除记录',
      content: `确认将选中的 ${targetIds.length} 条记录移入回收站？之后仍可从回收站恢复。`,
      positiveText: '删除',
      negativeText: '取消',
      onPositiveClick: async () => {
        batchDeleting.value = true;
        try {
          const { data, error } = await batchDeleteItems({ ids: targetIds });

          if (error || !data) return;

          if (data.deleted) {
            window.$message?.success(`已删除 ${data.deleted} 条记录`);
          } else {
            window.$message?.warning('选中的记录已不在可删除范围');
          }

          if (data.missing.length) {
            window.$message?.warning(`${data.missing.length} 条记录已不存在或无权访问，已跳过`);
          }

          await reload();
        } finally {
          batchDeleting.value = false;
        }
      }
    });
  }

  function purgeSelected(ids: number[]) {
    if (purging.value || quickView.value !== LedgerView.Trash) return;

    const targetIds = [...ids];
    const purgeAll = targetIds.length === 0;

    window.$dialog?.warning({
      title: purgeAll ? '清空回收站' : `彻底删除 ${targetIds.length} 条记录`,
      content: purgeAll
        ? '确认清空回收站？当前数据权限范围内的全部回收站记录都会被彻底删除，且无法恢复。'
        : `确认彻底删除已勾选的 ${targetIds.length} 条记录？删除后无法恢复。`,
      positiveText: purgeAll ? '清空回收站' : '彻底删除',
      negativeText: '取消',
      positiveButtonProps: { type: 'error' },
      onPositiveClick: async () => {
        purging.value = true;
        try {
          const { data, error } = await purgeItems({
            ids: targetIds,
            purge_all: purgeAll || undefined
          });

          if (error || !data) return;

          if (data.purged) {
            window.$message?.success(
              purgeAll ? `回收站已清空，共彻底删除 ${data.purged} 条记录` : `已彻底删除 ${data.purged} 条记录`
            );
          } else if (!data.missing.length) {
            window.$message?.warning('回收站内没有可彻底删除的记录');
          }

          if (data.missing.length) {
            window.$message?.warning(`${data.missing.length} 条记录已不在回收站或无权访问，已跳过`);
          }

          await reload();
        } finally {
          purging.value = false;
        }
      }
    });
  }

  async function restoreItemToLedger(item: Api.Item.ListItem) {
    const { error } = await restoreItem(item.id);

    if (error) return;

    window.$message?.success('已恢复');
    await reload();
  }

  /** 批量操作统一入口：成功时刷新列表并返回 true，失败时保留页面草稿。 */
  async function runBatch(
    ids: number[],
    payload: Omit<Api.Item.BatchUpdatePayload, 'ids'>,
    describe: string
  ) {
    if (!ids.length) return false;

    const { data: result, error } = await batchUpdateItems({ ids, ...payload });

    if (error || !result) return false;

    window.$message?.success(`${describe}：${result.updated} 条`);

    if (result.missing.length) {
      window.$message?.warning(`${result.missing.length} 条记录已不存在，已跳过`);
    }

    await reload();
    return true;
  }

  /**
   * 所有会影响列表内容的条件的快照。
   *
   * 用序列化的结果比较，而不是逐个字段 watch：
   * 状态里的数组每次赋值都是新引用，逐个 watch 会因为"赋了个等值的新数组"而误判成条件变了。
   */
  const queryKey = computed(() =>
    JSON.stringify({
      keyword: filters.keyword,
      project_id: filters.project_id,
      type: [...filters.type].sort(),
      status: [...filters.status].sort(),
      priority: [...filters.priority].sort(),
      assignee_id: filters.assignee_id,
      sort: filters.sort,
      view: quickView.value,
      range: extraRange.value
    })
  );

  let autoReload = false;
  let searchTimer: number | undefined;
  onScopeDispose(() => window.clearTimeout(searchTimer));

  /**
   * 条件一变就重新查库，统一走 300ms 防抖：
   * 边打字边查会把后端打满，多个字段同时改也只发一次请求。
   */
  watch(queryKey, () => {
    if (!autoReload) return;

    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(() => {
      void reload();
    }, 300);
  });

  /**
   * 打开"条件变了自动重查"。
   *
   * 必须等页面跑完首次查询再打开：applyQuery 会把 URL 上的条件搬进状态，
   * 那一步不是用户操作，不该紧接着再查一次。
   */
  function enableAutoReload() {
    autoReload = true;
  }

  watch(
    () => route.query,
    () => {
      if (JSON.stringify(route.query) === appliedQuerySnapshot) return;
      applyQuery();
    }
  );

  return {
    QUICK_VIEWS,
    filters,
    quickView,
    activeViewHint,
    extraRangeLabels,
    hasFilters,
    buildParams,
    applyQuery,
    enableAutoReload,
    switchView,
    resetFilters,
    exportExcel,
    batchDeleting,
    purging,
    changeStatus,
    removeItem,
    removeSelected,
    purgeSelected,
    restoreItemToLedger,
    runBatch
  };
}
