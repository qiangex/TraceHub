<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchItems } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import { useLedger } from '@/hooks/business/use-ledger';
import { useAuth } from '@/hooks/business/use-auth';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { LedgerView } from '@/enum';
import { PERM_ITEM_ADD, PERM_ITEM_EDIT, PERM_ITEM_REMOVE } from '@/constants/permissions';
import ItemsBatchBar from './components/items-batch-bar.vue';
import { createBatchDraft, getBatchPayload, hasBatchChanges } from './modules/batch-draft';
import ItemsFilterBar from './components/items-filter-bar.vue';
import { createItemColumns } from './modules/table-columns';

/**
 * 记录台账：工具条 + 查询条 + 表格装在一张卡片里，业务逻辑在 hooks/business/use-ledger。
 * 筛选本来在左侧竖排，固定吃掉两百多像素；挪到表格上方后表格才能占满整行。
 */
type ItemListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Item.ListItem>>;

const router = useRouter();
const metaStore = useMetaStore();
const { hasAuth } = useAuth();
const { bool: formVisible } = useBoolean();

const editing = ref<Api.Item.ListItem | null>(null);
const checkedIds = ref<number[]>([]);
const batchPending = ref(false);
const batchDraft = reactive(createBatchDraft());

const ledger = useLedger(reload);

/** 表头排序：naive 报的是列 key + 方向，这里翻成后端认识的 sort 口径 */
type SorterState = {
  columnKey?: string | number;
  order: 'ascend' | 'descend' | false;
};

const DEFAULT_SORT = '-updated_at';

const SORT_FIELD_BY_COLUMN: Record<string, string> = {
  code: 'id',
  title: 'title',
  priority: 'priority',
  due_date: 'due_date'
};

const canAddItems = computed(() => hasAuth(PERM_ITEM_ADD));
const canEditItems = computed(() => hasAuth(PERM_ITEM_EDIT));
const canRemoveItems = computed(() => hasAuth(PERM_ITEM_REMOVE));
const canBatchModify = computed(() => canEditItems.value || canRemoveItems.value);
const canReset = computed(() => ledger.hasFilters.value || ledger.quickView.value !== LedgerView.All);
const canExport = computed(() => ledger.quickView.value !== LedgerView.Trash);
const canBatchManage = computed(() => ledger.quickView.value !== LedgerView.Trash && canBatchModify.value);
const canPurge = computed(() => ledger.quickView.value === LedgerView.Trash && canRemoveItems.value);
const canSelectItems = computed(() =>
  ledger.quickView.value === LedgerView.Trash ? canRemoveItems.value : canBatchModify.value
);
const canCreateItems = computed(
  () =>
    canAddItems.value &&
    (ledger.quickView.value === LedgerView.All || ledger.quickView.value === LedgerView.Mine)
);
const currentView = computed(
  () => ledger.QUICK_VIEWS.find(view => view.key === ledger.quickView.value) ?? ledger.QUICK_VIEWS[0]
);
const emptyState = computed(() => {
  if (ledger.quickView.value === LedgerView.Trash) {
    return {
      icon: 'mdi:delete-empty-outline',
      title: '回收站为空',
      description: '删除的记录会先放在这里，仍可恢复。',
      actionLabel: '回到全部记录',
      action: 'all' as const
    };
  }

  if (ledger.hasFilters.value) {
    return {
      icon: 'mdi:filter-off-outline',
      title: '没有匹配的记录',
      description: '当前筛选条件下没有结果，清除筛选后再试。',
      actionLabel: '清除筛选',
      action: 'reset' as const
    };
  }

  if (ledger.quickView.value === LedgerView.Mine) {
    return {
      icon: 'mdi:account-check-outline',
      title: '「我负责的」暂无记录',
      description: '目前没有指派给你的记录，可以回到全部记录继续查看。',
      actionLabel: '回到全部记录',
      action: 'all' as const
    };
  }

  if (ledger.quickView.value === LedgerView.Overdue) {
    return {
      icon: 'mdi:check-circle-outline',
      title: '没有已超期的记录',
      description: '当前没有过了截止日期仍未结束的记录。',
      actionLabel: '回到全部记录',
      action: 'all' as const
    };
  }

  return {
    icon: 'mdi:notebook-plus-outline',
    title: '还没有记录',
    description: '从一条问题、需求或待办开始，把项目过程沉淀下来。',
    actionLabel: '创建第一条记录',
    action: 'create' as const
  };
});
const { columns, data, loading, pagination, mobilePagination, getData, getDataByPage } = useNaivePaginatedTable<
  ItemListResponse,
  Api.Item.ListItem
>({
  // 分页条件只取表格自己的状态；api 必须显式写返回类型，否则入参推导会循环。
  api: (): Promise<ItemListResponse> =>
    fetchItems({
      ...ledger.buildParams(),
      page: pagination.page,
      pageSize: pagination.pageSize
    }),
  transform: pageResultTransform,
  immediate: false,
  columns: () =>
    createItemColumns({
      quickView: ledger.quickView.value,
      rowNumberOf,
      sortOrderOf,
      onOpen: openDetail,
      onChangeStatus: ledger.changeStatus,
      onEdit: openEdit,
      onRemove: ledger.removeItem,
      onRestore: ledger.restoreItemToLedger,
      canEdit: canEditItems.value,
      canRemove: canRemoveItems.value,
      canSelect: canSelectItems.value
    }),
  paginationProps: { pageSizes: [10, 20, 50, 100] }
});

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

/** 序号接着上一页往下数，翻到第二页不会又从 1 开始 */
function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;

  return (page - 1) * pageSize + rowIndex + 1;
}

/** 列头的排序箭头跟着 filters.sort 走，和工具栏下拉是同一个值 */
function sortOrderOf(field: string): 'ascend' | 'descend' | false {
  const current = ledger.filters.sort;

  if (current.replace(/^[-+]/, '') !== field) return false;

  return current.startsWith('-') ? 'descend' : 'ascend';
}

/**
 * 点表头：升序 → 降序 → 回默认。方向自己算、不看 naive 给的 order
 * （它第一下给的是降序），箭头由 sortOrderOf 受控，不受 naive 内部状态影响。
 */
function handleSorter(payload: SorterState | SorterState[] | null) {
  if (!payload || Array.isArray(payload)) return;

  const field = SORT_FIELD_BY_COLUMN[String(payload.columnKey)];

  if (!field) return;

  const current = ledger.filters.sort;

  if (current.replace(/^[-+]/, '') !== field) {
    ledger.filters.sort = field;
  } else if (!current.startsWith('-')) {
    ledger.filters.sort = `-${field}`;
  } else {
    ledger.filters.sort = DEFAULT_SORT;
  }
}

async function reload() {
  checkedIds.value = [];
  resetBatchDraft();
  await getDataByPage(1);
}

function resetBatchDraft() {
  Object.assign(batchDraft, createBatchDraft());
}

function clearSelection() {
  checkedIds.value = [];
  resetBatchDraft();
}

function switchQuickView(view: LedgerView) {
  clearSelection();
  ledger.switchView(view);
}

function updateCheckedIds(keys: Array<string | number>) {
  const ids = keys as number[];
  if (!ids.length) resetBatchDraft();
  checkedIds.value = ids;
}

function submitBatch(summary: string) {
  if (!canEditItems.value || !checkedIds.value.length || !hasBatchChanges(batchDraft) || batchPending.value) return;

  const ids = [...checkedIds.value];
  const payload = getBatchPayload(batchDraft);

  window.$dialog?.warning({
    title: '确认批量修改',
    content: `将同时修改 ${ids.length} 条记录：\n${summary}\n\n确认提交？`,
    contentStyle: { whiteSpace: 'pre-line' },
    positiveText: '确认修改',
    negativeText: '取消',
    onPositiveClick: async () => {
      batchPending.value = true;
      try {
        const applied = await ledger.runBatch(ids, payload, '批量修改完成');
        if (!applied) return;

        clearSelection();
      } finally {
        batchPending.value = false;
      }
    }
  });
}

function openCreate() {
  if (!canAddItems.value) return;
  editing.value = null;
  formVisible.value = true;
}

function openEdit(item: Api.Item.ListItem) {
  if (!canEditItems.value) return;
  editing.value = item;
  formVisible.value = true;
}

function openDetail(item: Api.Item.ListItem) {
  router.push({ name: 'ledger_item', params: { id: item.id } });
}

function handleEmptyAction(action: 'create' | 'reset' | 'all') {
  if (action === 'create') {
    openCreate();
    return;
  }

  if (action === 'reset') {
    ledger.resetFilters();
    return;
  }

  switchQuickView(LedgerView.All);
}

function rowKey(row: Api.Item.ListItem) {
  return row.id;
}

onMounted(async () => {
  metaStore.load();

  ledger.applyQuery();
  await getData();

  // 等首次查询落地再开自动重查，否则 applyQuery 会多带一次请求
  ledger.enableAutoReload();
});

itemChangedBus.on(reload);
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <div class="card flex min-h-0 flex-1 flex-col overflow-hidden shadow-sm">
      <div class="flex flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NRadioGroup :value="ledger.quickView.value" size="small" @update:value="switchQuickView">
          <NRadioButton v-for="view in ledger.QUICK_VIEWS" :key="view.key" :value="view.key">
            {{ view.label }}
          </NRadioButton>
        </NRadioGroup>
        <span class="hidden text-12px text-muted lg:inline">{{ currentView.hint }}</span>
        <NTag class="ml-auto tabular-nums" size="tiny" round :bordered="false">{{ pagination.itemCount }} 条</NTag>
      </div>

      <ItemsFilterBar
        :filters="ledger.filters"
        :extra-range-labels="ledger.extraRangeLabels.value"
        :can-reset="canReset"
        :assignee-locked="ledger.quickView.value === LedgerView.Mine"
        @patch="patch => Object.assign(ledger.filters, patch)"
        @reset="ledger.resetFilters"
      >
        <template #actions>
          <NButton v-if="canCreateItems" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            新建记录
          </NButton>
          <NButton
            v-if="canExport"
            size="small"
            secondary
            :disabled="!pagination.itemCount"
            title="导出当前筛选结果为 Excel"
            @click="ledger.exportExcel"
          >
            <template #icon><SvgIcon icon="mdi:file-excel-outline" /></template>
            导出表格
          </NButton>
          <NButton
            v-if="canPurge"
            size="small"
            type="error"
            secondary
            :loading="ledger.purging.value"
            :title="
              checkedIds.length
                ? `彻底删除已勾选的 ${checkedIds.length} 条记录`
                : '未勾选时，将彻底删除回收站内全部记录'
            "
            @click="ledger.purgeSelected(checkedIds)"
          >
            <template #icon><SvgIcon icon="mdi:delete-forever-outline" /></template>
            彻底删除{{ checkedIds.length ? ` ${checkedIds.length}` : '' }}
          </NButton>
        </template>
      </ItemsFilterBar>

      <ItemsBatchBar
        v-if="checkedIds.length && canBatchManage"
        class="mx-16px mb-12px"
        :count="checkedIds.length"
        :pending="batchPending"
        :deleting="ledger.batchDeleting.value"
        :draft="batchDraft"
        :can-edit="canEditItems"
        :can-remove="canRemoveItems"
        @patch="patch => Object.assign(batchDraft, patch)"
        @submit="submitBatch"
        @delete="ledger.removeSelected(checkedIds)"
        @clear="clearSelection"
      />

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-8px border border-line">
          <NDataTable
            remote
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :pagination="false"
            :columns="columns"
            :data="data"
            :loading="loading"
            :checked-row-keys="checkedIds"
            :row-key="rowKey"
            :scroll-x="tableScrollX"
            @update:sorter="handleSorter"
            @update:checked-row-keys="updateCheckedIds"
          >
            <template #empty>
              <div class="flex flex-col items-center gap-8px px-20px py-62px text-center">
                <SvgIcon :icon="emptyState.icon" class="text-32px text-muted" />
                <p class="m-0 text-13px font-550 text-ink">
                  {{ emptyState.title }}
                </p>
                <p class="m-0 max-w-440px text-11px leading-relaxed text-muted">
                  {{ emptyState.description }}
                </p>
                <NButton size="small" type="primary" class="mt-4px" @click="handleEmptyAction(emptyState.action)">
                  {{ emptyState.actionLabel }}
                </NButton>
              </div>
            </template>
          </NDataTable>
        </div>

        <div class="mt-12px flex shrink-0 justify-end">
          <NPagination v-bind="mobilePagination" />
        </div>
      </div>
    </div>

    <ItemFormDialog v-if="canEditItems || canAddItems" v-model:visible="formVisible" :item="editing" @saved="reload" />
  </div>
</template>

<style src="@/styles/pages/ledger/items.css"></style>
