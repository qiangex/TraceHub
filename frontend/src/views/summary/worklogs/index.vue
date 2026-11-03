<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import dayjs from 'dayjs';
import type { DataTableSortState } from 'naive-ui';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { exportWorklogs, fetchWorklogs, fetchWorklogSummary } from '@/service/api';
import { useWorklogMutations } from '@/hooks/business/worklog';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { downloadBlob } from '@/utils/common';
import WorklogFilterBar from './modules/filter-bar.vue';
import type { WorklogPeriodMode } from './modules/period-options';
import { createWorklogColumns } from './modules/table-columns';
import type { WorklogSortField } from './modules/table-columns';
import WorklogFormDialog from './modules/worklog-form-dialog.vue';
import WorklogOverview from './modules/worklog-overview.vue';
import WorklogReportDialog from './modules/worklog-report-dialog.vue';

type WorklogListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Worklog.Item>>;

const metaStore = useMetaStore();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const { bool: reportVisible, setTrue: showReport } = useBoolean();
const { batchRemoving, removeWorklog, removeWorklogs } = useWorklogMutations();

const authStore = useAuthStore();
const currentUserId = Number(authStore.userInfo.userId) || null;
const currentMonth = dayjs().format('YYYY-MM');
const periodMode = ref<WorklogPeriodMode>('this_month');
const dateRange = ref<[string, string] | null>(monthRange(currentMonth));
const projectId = ref<number | null>(null);
const userId = ref<number | null>(currentUserId);
const kind = ref<Api.Worklog.Kind | null>(null);
const relation = ref<'linked' | 'unlinked' | null>(null);
const sortState = ref<{ field: WorklogSortField; order: 'ascend' | 'descend' } | null>(null);
const checkedIds = ref<number[]>([]);
const overviewDimension = ref<'project' | 'user'>('project');
const summary = ref<Api.Worklog.Summary | null>(null);
const editing = ref<Api.Worklog.Item | null>(null);
const reportFilters = ref<Api.Worklog.ReportFilters>({});
let summaryRequestSequence = 0;

function monthRange(month: string): [string, string] {
  return [dayjs(month).startOf('month').format('YYYY-MM-DD'), dayjs(month).endOf('month').format('YYYY-MM-DD')];
}

function rangeLabel(range: [string, string]) {
  const [start, end] = range;

  if (dayjs(start).isSame(dayjs(end), 'day')) return dayjs(start).format('YYYY 年 M 月 D 日');
  if (dayjs(start).isSame(dayjs(end), 'year')) {
    return `${dayjs(start).format('YYYY 年 M 月 D 日')} - ${dayjs(end).format('M 月 D 日')}`;
  }

  return `${dayjs(start).format('YYYY 年 M 月 D 日')} - ${dayjs(end).format('YYYY 年 M 月 D 日')}`;
}

const filters = computed<Api.Worklog.Filters>(() => {
  const base = {
    project_id: projectId.value,
    user_id: userId.value,
    kind: kind.value,
    has_item: relation.value === null ? null : relation.value === 'linked',
    sort: sortState.value ? `${sortState.value.order === 'descend' ? '-' : ''}${sortState.value.field}` : '-work_date'
  };

  if (periodMode.value === 'this_month') return { ...base, month: currentMonth };
  if (periodMode.value === 'last_month') return { ...base, month: dayjs().subtract(1, 'month').format('YYYY-MM') };
  if (periodMode.value === 'last_three_months') {
    return {
      ...base,
      date_from: dayjs().subtract(2, 'month').startOf('month').format('YYYY-MM-DD'),
      date_to: dayjs().format('YYYY-MM-DD')
    };
  }
  if (periodMode.value === 'custom') {
    return {
      ...base,
      date_from: dateRange.value?.[0] ?? null,
      date_to: dateRange.value?.[1] ?? null
    };
  }

  return base;
});

const periodLabel = computed(() => {
  if (periodMode.value === 'this_month') return dayjs(currentMonth).format('YYYY 年 M 月');
  if (periodMode.value === 'last_month') return dayjs().subtract(1, 'month').format('YYYY 年 M 月');
  if (periodMode.value === 'last_three_months') {
    return rangeLabel([
      dayjs().subtract(2, 'month').startOf('month').format('YYYY-MM-DD'),
      dayjs().format('YYYY-MM-DD')
    ]);
  }
  if (periodMode.value === 'custom' && dateRange.value) return rangeLabel(dateRange.value);

  return '全部时间';
});
const selectedUserLabel = computed(() => {
  if (userId.value === currentUserId) return '我的工时';
  if (userId.value == null) return '全部成员';

  return metaStore.userOptions.find(option => option.value === userId.value)?.label ?? '指定成员';
});
const selectedProjectLabel = computed(
  () => metaStore.projectOptions.find(option => option.value === projectId.value)?.label ?? '全部项目'
);
const selectedKindLabel = computed(() => {
  if (kind.value === 'actual') return '实际报工';
  if (kind.value === 'adjust') return '事后调整';

  return '全部类别';
});
const canReset = computed(
  () =>
    periodMode.value !== 'this_month' ||
    dateRange.value?.join('|') !== monthRange(currentMonth).join('|') ||
    projectId.value !== null ||
    userId.value !== currentUserId ||
    kind.value !== null ||
    relation.value !== null
);
const overviewTitle = computed(() => {
  if (userId.value === currentUserId) return '我的工时投入';
  if (userId.value == null) return '团队工时投入';

  return `${selectedUserLabel.value}的工时投入`;
});
const totalDaysLabel = computed(() =>
  Number(summary.value?.total_days ?? 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
);
const tableThemeOverrides = { borderColor: 'var(--th-line)' };

const { columns, data, loading, pagination, mobilePagination, getData } =
  useNaivePaginatedTable<WorklogListResponse, Api.Worklog.Item>({
    api: (): Promise<WorklogListResponse> =>
      fetchWorklogs({
        ...filters.value,
        page: pagination.page,
        pageSize: pagination.pageSize
      }),
    transform: pageResultTransform,
    immediate: false,
    columns: () =>
      createWorklogColumns({
        rowNumberOf,
        sortOrderOf,
        onEdit: openEdit,
        onRemove: remove
      }),
    paginationProps: { pageSizes: [10, 20, 50, 100] }
  });

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;

  return (page - 1) * pageSize + rowIndex + 1;
}

function updateCheckedIds(keys: Array<string | number>) {
  checkedIds.value = keys as number[];
}

function sortOrderOf(field: WorklogSortField) {
  return sortState.value?.field === field ? sortState.value.order : false;
}

function handleSorter(payload: DataTableSortState | DataTableSortState[] | null) {
  const sorter = Array.isArray(payload) ? payload[0] : payload;
  const field = sorter?.columnKey as WorklogSortField | undefined;

  if (
    !field ||
    !['title', 'work_date', 'kind', 'user_name', 'project_name', 'dept_name', 'days'].includes(field)
  ) {
    return;
  }

  if (sortState.value?.field !== field) {
    sortState.value = { field, order: 'ascend' };
  } else if (sortState.value.order === 'ascend') {
    sortState.value = { field, order: 'descend' };
  } else {
    sortState.value = null;
  }

  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }

  void getData();
}

async function loadSummary() {
  const sequence = ++summaryRequestSequence;
  const { data: summaryData } = await fetchWorklogSummary(filters.value);

  if (sequence !== summaryRequestSequence) return;

  summary.value = summaryData;
}

async function refresh() {
  checkedIds.value = [];
  await loadSummary();
  await getData();
}

async function exportExcel() {
  const { blob, filename } = await exportWorklogs(filters.value);

  if (!blob || !filename) {
    window.$message?.error('导出失败');
    return;
  }

  downloadBlob(blob, filename);
}

function openReport() {
  reportFilters.value = {
    ...filters.value,
    ...(checkedIds.value.length ? { ids: [...checkedIds.value] } : {})
  };
  showReport();
}

function resetFilters() {
  periodMode.value = 'this_month';
  dateRange.value = monthRange(currentMonth);
  projectId.value = null;
  userId.value = currentUserId;
  kind.value = null;
  relation.value = null;
  sortState.value = null;
}

function openCreate() {
  editing.value = null;
  openForm();
}

function openEdit(row: Api.Worklog.Item) {
  editing.value = row;
  openForm();
}

function remove(row: Api.Worklog.Item) {
  window.$dialog?.warning({
    title: '删除报工',
    content: `确认删除 ${row.work_date} 的 ${row.days} 人天？`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const removed = await removeWorklog(row.id);

      if (!removed) return;

      window.$message?.success('已删除');
      await refresh();
    }
  });
}

function removeSelected() {
  const ids = [...checkedIds.value];
  if (!ids.length || batchRemoving.value) return;

  window.$dialog?.warning({
    title: '批量删除报工',
    content: `确认删除勾选的 ${ids.length} 笔报工？删除后无法恢复。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const result = await removeWorklogs(ids);
      if (!result) return;

      if (result.missing.length) {
        window.$message?.warning(`已删除 ${result.deleted} 笔，${result.missing.length} 笔已不存在或无权访问`);
      } else {
        window.$message?.success(`已删除 ${result.deleted} 笔报工`);
      }

      await refresh();
    }
  });
}

watch(
  [periodMode, dateRange, projectId, userId, kind, relation],
  async () => {
    checkedIds.value = [];
    await loadSummary();

    if (pagination.page !== 1) {
      pagination.page = 1;
      return;
    }

    await getData();
  },
  { immediate: true }
);

onMounted(() => {
  metaStore.load();
});
</script>

<template>
  <div class="worklog-page flex min-w-0 flex-1 flex-col">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <WorklogOverview
        v-model:dimension="overviewDimension"
        :summary="summary"
        :period-label="periodLabel"
        :selected-project-label="selectedProjectLabel"
        :selected-user-label="selectedUserLabel"
        :selected-kind-label="selectedKindLabel"
        :overview-title="overviewTitle"
        :total-days-label="totalDaysLabel"
      />

      <WorklogFilterBar
        v-model:period-mode="periodMode"
        v-model:date-range="dateRange"
        v-model:project-id="projectId"
        v-model:user-id="userId"
        v-model:kind="kind"
        v-model:relation="relation"
        :project-options="metaStore.projectOptions"
        :user-options="metaStore.userOptions"
        :can-reset="canReset"
        :can-report="Boolean(pagination.itemCount)"
        :can-export="Boolean(pagination.itemCount)"
        :selected-count="checkedIds.length"
        :deleting="batchRemoving"
        @reset="resetFilters"
        @report="openReport"
        @export="exportExcel"
        @create="openCreate"
        @delete="removeSelected"
      />

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="mb-9px flex shrink-0 flex-wrap items-center gap-8px">
          <h2 class="m-0 text-13px font-600 text-ink">工时明细</h2>
          <span class="text-11px text-muted">共 {{ pagination.itemCount }} 笔</span>
          <span v-if="checkedIds.length" class="text-11px text-primary">已选 {{ checkedIds.length }} 笔</span>
          <span class="ml-auto hidden text-11px text-muted lg:inline">工时单位为人天，支持 0.5 半日</span>
        </div>

        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            remote
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :data="data"
            :loading="loading"
            :scroll-x="tableScrollX"
            :pagination="false"
            :checked-row-keys="checkedIds"
            :row-key="row => row.id"
            :columns="columns"
            :theme-overrides="tableThemeOverrides"
            @update:sorter="handleSorter"
            @update:checked-row-keys="updateCheckedIds"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">本区间还没有报工</p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <span class="text-12px text-muted">共 {{ pagination.itemCount }} 笔报工</span>
          <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </div>

    <WorklogFormDialog v-model:visible="formVisible" :worklog="editing" @saved="refresh" />
    <WorklogReportDialog v-model:visible="reportVisible" :filters="reportFilters" />
  </div>
</template>

<style src="./modules/worklog-theme.css"></style>
