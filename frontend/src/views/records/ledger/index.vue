<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { ITEM_STATUSES, ITEM_TYPES } from '@/constants/business';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchItemList } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import { useLedger } from '@/hooks/business/ledger';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import BatchBar from './modules/batch-bar.vue';
import FilterPanel from './modules/filter-panel.vue';
import { createItemColumns } from './modules/table-columns';

/**
 * 记录台账：左侧筛选面板 + 右侧列表主区，业务逻辑在 hooks/business/ledger。
 */
type ItemListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Item.ListItem>>;

const router = useRouter();
const metaStore = useMetaStore();
const { bool: formVisible } = useBoolean();

const editing = ref<Api.Item.ListItem | null>(null);
const checkedIds = ref<number[]>([]);
const batchPending = ref(false);

const ledger = useLedger(reload);

const typeOptions = ITEM_TYPES.map(entry => ({ label: entry.label, value: entry.value }));
const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));
const sortOptions = [
  { label: '最近更新', value: '-updated_at' },
  { label: '创建时间', value: '-created_at' },
  { label: '截止日期', value: 'due_date' },
  { label: '优先级', value: 'priority' }
];

const { columns, data, loading, pagination, mobilePagination, getData, getDataByPage } = useNaivePaginatedTable<
  ItemListResponse,
  Api.Item.ListItem
>({
  // 分页条件直接取表格自己的分页状态，避免维护第二份、以及和响应里的 pageSize 对不上导致重复查询。
  // 这里必须显式写返回类型：api 的入参推导依赖 pagination，而 pagination 又来自本次调用，不写就会循环推导。
  api: (): Promise<ItemListResponse> =>
    fetchItemList({
      ...ledger.buildParams(),
      page: pagination.page,
      pageSize: pagination.pageSize
    }),
  transform: pageResultTransform,
  immediate: false,
  columns: () =>
    createItemColumns({
      quickView: ledger.quickView.value,
      onChangeStatus: ledger.changeStatus,
      onEdit: openEdit,
      onRemove: ledger.removeItem,
      onRestore: ledger.restoreItemToLedger
    }),
  paginationProps: { pageSizes: [10, 20, 50, 100] }
});

async function reload() {
  checkedIds.value = [];
  await getDataByPage(1);
}

/** 选中记录后的批量操作：跑完刷新列表并清空选择 */
async function runBatch(payload: Omit<Api.Item.BatchPayload, 'ids'>, describe: string) {
  batchPending.value = true;
  try {
    await ledger.runBatch(checkedIds.value, payload, describe);
    checkedIds.value = [];
  } finally {
    batchPending.value = false;
  }
}

function openCreate() {
  editing.value = null;
  formVisible.value = true;
}

function openEdit(item: Api.Item.ListItem) {
  editing.value = item;
  formVisible.value = true;
}

function rowProps(row: Api.Item.ListItem) {
  return {
    style: 'cursor: pointer',
    onClick: (event: MouseEvent) => {
      // 勾选框、状态下拉、行内按钮都长在行里，点它们不应该跳详情
      const target = event.target as HTMLElement | null;

      if (target?.closest('.n-checkbox, .n-select, .n-button, a, button')) return;

      router.push({ name: 'item', params: { id: row.id } });
    }
  };
}

function rowKey(row: Api.Item.ListItem) {
  return row.id;
}

onMounted(async () => {
  metaStore.load();

  // 先把 URL 上的条件搬进状态，再用它们查第一次
  ledger.applyQuery();
  await getData();

  // 首次查询完成后再打开自动重查，否则 applyQuery 会多带一次请求
  ledger.enableAutoReload();
});

// 别处新建 / 修改了记录，台账跟着刷新
itemChangedBus.on(reload);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader>
      <template #left>
        <span class="text-12px text-muted">
          {{ ledger.activeViewLabel.value }} · 共 {{ pagination.itemCount }} 条
        </span>
        <NSelect v-model:value="ledger.filters.sort" class="w-140px" size="small" :options="sortOptions" />
      </template>
      <template #actions>
        <NButton quaternary @click="router.push({ name: 'documents' })">
          <template #icon><SvgIcon icon="mdi:file-document-import-outline" /></template>
          导入文档
        </NButton>
        <NButton quaternary @click="ledger.subscribeCalendar">
          <template #icon><SvgIcon icon="mdi:calendar-check-outline" /></template>
          日历订阅
        </NButton>
        <NButton :disabled="!pagination.itemCount" @click="ledger.exportCsv">
          <template #icon><SvgIcon icon="mdi:download-outline" /></template>
          导出 CSV
        </NButton>
        <NButton type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <div class="flex flex-col gap-16px lg:flex-row lg:items-start lg:gap-20px">
      <FilterPanel
        :quick-views="ledger.QUICK_VIEWS"
        :quick-view="ledger.quickView.value"
        :filters="ledger.filters"
        :extra-range-labels="ledger.extraRangeLabels.value"
        :has-filters="ledger.hasFilters.value"
        :project-options="metaStore.projectOptions"
        :user-options="metaStore.userOptions"
        :type-options="typeOptions"
        :status-options="statusOptions"
        @switch-view="ledger.switchView"
        @patch="patch => Object.assign(ledger.filters, patch)"
        @reset="ledger.resetFilters"
      />

      <div class="card min-w-0 flex-1 overflow-hidden">
        <!-- 选中记录后才出现，平时不占位置 -->
        <BatchBar
          v-if="checkedIds.length"
          :count="checkedIds.length"
          :pending="batchPending"
          :user-options="metaStore.userOptions"
          :tag-options="metaStore.tagOptions"
          :status-options="statusOptions"
          @change-status="status => runBatch({ status }, '已改状态')"
          @assign-assignee="id => runBatch({ assignee_id: id }, '已改负责人')"
          @add-tag="id => runBatch({ add_tag_ids: [id] }, '已加标签')"
          @clear-assignee="runBatch({ clear_assignee: true }, '已清空负责人')"
          @mark-done="runBatch({ status: 'done' }, '已标记完成')"
          @clear="checkedIds = []"
        />

        <NDataTable
          remote
          size="small"
          :bordered="false"
          :columns="columns"
          :data="data"
          :loading="loading"
          :checked-row-keys="checkedIds"
          :row-props="rowProps"
          :row-key="rowKey"
          :pagination="mobilePagination"
          :scroll-x="960"
          @update:checked-row-keys="(keys: Array<string | number>) => (checkedIds = keys as number[])"
        />
      </div>
    </div>

    <ItemFormDialog v-model:visible="formVisible" :item="editing" @saved="reload" />
  </div>
</template>

<style scoped></style>
