<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { DataTableSortState } from 'naive-ui';
import dayjs from 'dayjs';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { downloadBlob } from '@/utils/common';
import { exportWorklogs, fetchWorklogs, fetchWorklogReport, fetchWorklogSummary } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { useWorklogMutations } from '@/hooks/business/use-worklog-mutations';
import { useQueryEnum } from '@/hooks/common/route-query';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import WorklogFilterBar from './components/worklog-filter-bar.vue';
import { createWorklogGroupColumns } from './modules/group-columns';
import type { WorklogGroupRow } from './modules/group-columns';
import type { WorklogPeriodMode } from './modules/period-options';
import { createWorklogColumns } from './modules/table-columns';
import type { WorklogSortField } from './modules/table-columns';
import WorklogFormDialog from './components/worklog-form-dialog.vue';
import WorklogOverview from './components/worklog-overview.vue';
import WorklogReportDialog from './components/worklog-report-dialog.vue';

type WorklogListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Worklog.ListItem>>;

const metaStore = useMetaStore();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const { bool: reportVisible, setTrue: showReport } = useBoolean();
const { batchRemoving, removeWorklog, removeWorklogs } = useWorklogMutations();

const authStore = useAuthStore();
const currentUserId = Number(authStore.userInfo.userId) || null;
const currentMonth = dayjs().format('YYYY-MM');
const viewMode = useQueryEnum('view', ['group', 'detail'] as const, 'group');
const periodMode = ref<WorklogPeriodMode>('this_month');
const dateRange = ref<[string, string] | null>(monthRange(currentMonth));
const projectId = ref<number | null>(null);
const userId = ref<number | null>(currentUserId);
const kind = ref<Api.Worklog.Kind | null>(null);
const relation = ref<'linked' | 'unlinked' | null>(null);
const sortState = ref<{ field: WorklogSortField; order: 'ascend' | 'descend' } | null>(null);
const checkedIds = ref<number[]>([]);
const overviewDimension = useQueryEnum('dimension', ['project', 'user'] as const, 'project');
const summary = ref<Api.Worklog.Summary | null>(null);
const editing = ref<Api.Worklog.ListItem | null>(null);
const reportFilters = ref<Api.Worklog.ReportFilters>({});
const groupRows = ref<WorklogGroupRow[]>([]);
const groupLoading = ref(false);
const groupPage = ref(1);
const groupPageSize = ref(10);
let summaryRequestSequence = 0;
let groupRequestSequence = 0;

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
const { columns, data, loading, pagination, getData } = useNaivePaginatedTable<
  WorklogListResponse,
  Api.Worklog.ListItem
>({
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

const totalWorklogCount = computed(() => summary.value?.total_count ?? pagination.itemCount);
const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);
const groupColumns = createWorklogGroupColumns({ onEdit: openEdit, onRemove: remove });
const groupTableScrollX = computed(() =>
  groupColumns.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);
const pagedGroupRows = computed(() => {
  const start = (groupPage.value - 1) * groupPageSize.value;
  return groupRows.value.slice(start, start + groupPageSize.value);
});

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

  if (!field || !['title', 'work_date', 'kind', 'user_name', 'project_name', 'dept_name', 'days'].includes(field)) {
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

async function loadGroups() {
  const sequence = ++groupRequestSequence;
  const query = JSON.stringify(filters.value);
  groupLoading.value = true;

  try {
    const { data: report, error } = await fetchWorklogReport(filters.value);

    if (sequence !== groupRequestSequence || query !== JSON.stringify(filters.value)) return;

    if (error || !report) {
      groupRows.value = [];
      return;
    }

    groupRows.value = report.groups
      .flatMap(group =>
        group.entries.map(entry => ({
          ...entry,
          key: `${group.user?.id ?? 'none'}:${entry.item_id ?? entry.worklogs[0]?.id ?? entry.code}`,
          user: group.user
        }))
      )
      .sort((left, right) => right.last_work_date.localeCompare(left.last_work_date));

    const lastPage = Math.max(1, Math.ceil(groupRows.value.length / groupPageSize.value));
    if (groupPage.value > lastPage) groupPage.value = lastPage;
  } finally {
    if (sequence === groupRequestSequence) groupLoading.value = false;
  }
}

async function refresh() {
  checkedIds.value = [];
  await loadSummary();

  if (viewMode.value === 'group') {
    await loadGroups();
    return;
  }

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

function openEdit(row: Api.Worklog.ListItem) {
  editing.value = row;
  openForm();
}

function remove(row: Api.Worklog.ListItem) {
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

    if (viewMode.value === 'group') {
      groupPage.value = 1;
      await loadGroups();
      return;
    }

    if (pagination.page !== 1) {
      pagination.page = 1;
      return;
    }

    await getData();
  },
  { immediate: true }
);

watch(viewMode, async mode => {
  checkedIds.value = [];

  if (mode === 'group') {
    groupPage.value = 1;
    await loadGroups();
    return;
  }

  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }

  await getData();
});

onMounted(() => {
  metaStore.load();
});
</script>

<template>
  <div class="worklog-page flex min-h-0 min-w-0 flex-1 flex-col">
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

    <div class="card worklog-detail-card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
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
        @reset="resetFilters"
      >
        <template #actions>
          <NRadioGroup v-model:value="viewMode" size="small">
            <NRadioButton value="group">按记录</NRadioButton>
            <NRadioButton value="detail">逐笔</NRadioButton>
          </NRadioGroup>
          <span class="inline text-10.5px text-muted">
            {{ viewMode === 'group' ? '单位：人天 · 展开查看逐笔' : '单位：人天 · 支持 0.5 半日' }}
          </span>
          <NButton
            size="small"
            secondary
            :disabled="!totalWorklogCount"
            :title="checkedIds.length ? `只上报勾选的 ${checkedIds.length} 笔报工` : '按当前筛选条件上报全部报工'"
            @click="openReport"
          >
            <template #icon><SvgIcon icon="mdi:clipboard-text-outline" /></template>
            上报名单{{ checkedIds.length ? ` ${checkedIds.length}` : '' }}
          </NButton>
          <NButton size="small" secondary :disabled="!totalWorklogCount" @click="exportExcel">
            <template #icon><SvgIcon icon="mdi:file-excel-outline" /></template>
            导出表格
          </NButton>
          <NButton size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            记一笔工时
          </NButton>
          <NButton
            v-if="viewMode === 'detail' && checkedIds.length"
            size="tiny"
            secondary
            type="error"
            :loading="batchRemoving"
            @click="removeSelected"
          >
            <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
            删除所选
          </NButton>
        </template>
      </WorklogFilterBar>

      <div class="flex min-h-0 flex-1 flex-col px-14px pb-14px pt-10px">
        <div class="min-h-240px flex-1 overflow-hidden rd-9px border border-line">
          <NDataTable
            v-if="viewMode === 'group'"
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :data="pagedGroupRows"
            :loading="groupLoading"
            :scroll-x="groupTableScrollX"
            :pagination="false"
            :row-key="row => row.key"
            :columns="groupColumns"
          >
            <template #empty>
              <div class="worklog-empty">
                <span><SvgIcon icon="mdi:clock-plus-outline" /></span>
                <strong>本区间还没有报工</strong>
                <p>记一笔工时，汇总和明细会同步更新。</p>
                <NButton size="small" type="primary" secondary @click="openCreate">记一笔工时</NButton>
              </div>
            </template>
          </NDataTable>
          <NDataTable
            v-else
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
            @update:sorter="handleSorter"
            @update:checked-row-keys="updateCheckedIds"
          >
            <template #empty>
              <div class="worklog-empty">
                <span><SvgIcon icon="mdi:clock-plus-outline" /></span>
                <strong>本区间还没有报工</strong>
                <p>记一笔工时，汇总和明细会同步更新。</p>
                <NButton size="small" type="primary" secondary @click="openCreate">记一笔工时</NButton>
              </div>
            </template>
          </NDataTable>
        </div>

        <footer
          v-if="viewMode === 'group' && groupRows.length"
          class="mt-10px flex flex-wrap items-center justify-end gap-10px"
        >
          <NPagination
            v-model:page="groupPage"
            v-model:page-size="groupPageSize"
            :item-count="groupRows.length"
            :page-sizes="[10, 20, 50]"
            show-size-picker
            class="ml-auto"
          />
        </footer>
        <footer
          v-else-if="viewMode === 'detail' && pagination.itemCount"
          class="mt-10px flex flex-wrap items-center justify-end gap-10px"
        >
          <NPagination v-bind="pagination" class="ml-auto" />
        </footer>
      </div>
    </div>

    <WorklogFormDialog v-model:visible="formVisible" :worklog="editing" @saved="refresh" />
    <WorklogReportDialog v-model:visible="reportVisible" :filters="reportFilters" />
  </div>
</template>

<style src="@/styles/pages/summary/worklogs.css"></style>
