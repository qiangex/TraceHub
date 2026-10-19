<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import dayjs from 'dayjs';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { exportWorklogs, fetchWorklogs, fetchWorklogSummary } from '@/service/api';
import { useWorklogMutations } from '@/hooks/business/worklog';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { downloadBlob } from '@/utils/common';
import WorklogFilterBar from './modules/filter-bar.vue';
import { createWorklogColumns } from './modules/table-columns';
import WorklogFormDialog from './modules/worklog-form-dialog.vue';
import WorklogOverview from './modules/worklog-overview.vue';

type WorklogListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Worklog.Item>>;

const authStore = useAuthStore();
const metaStore = useMetaStore();
const { bool: formVisible, setTrue: openForm } = useBoolean();
const { removeWorklog } = useWorklogMutations();

const currentUserId = Number(authStore.userInfo.userId) || null;
const currentMonth = dayjs().format('YYYY-MM');
const month = ref(currentMonth);
const projectId = ref<number | null>(null);
const userId = ref<number | null>(currentUserId);
const summary = ref<Api.Worklog.Summary | null>(null);
const editing = ref<Api.Worklog.Item | null>(null);

const monthOptions = computed(() => {
  const options = Array.from({ length: 12 }, (_, index) => {
    const value = dayjs().subtract(index, 'month').format('YYYY-MM');
    return { label: dayjs(value).format('YYYY 年 M 月'), value };
  });

  return [...options, { label: '全部时间', value: '__all__' }];
});

const filters = computed<Api.Worklog.Filters>(() => ({
  month: month.value === '__all__' ? null : month.value,
  project_id: projectId.value,
  user_id: userId.value
}));

const periodLabel = computed(() => (month.value === '__all__' ? '全部时间' : dayjs(month.value).format('YYYY 年 M 月')));
const selectedUserLabel = computed(() => {
  if (userId.value === currentUserId) return '我的工时';
  if (userId.value == null) return '全部成员';

  return metaStore.userOptions.find(option => option.value === userId.value)?.label ?? '指定成员';
});
const selectedProjectLabel = computed(
  () => metaStore.projectOptions.find(option => option.value === projectId.value)?.label ?? '全部项目'
);
const canReset = computed(
  () => month.value !== currentMonth || projectId.value !== null || userId.value !== currentUserId
);
const overviewTitle = computed(() => {
  if (userId.value === currentUserId) return '我的工时投入';
  if (userId.value == null) return '团队工时投入';

  return `${selectedUserLabel.value}的工时投入`;
});
const totalDaysLabel = computed(() =>
  Number(summary.value?.total_days ?? 0).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
);
const scrollX = computed(() => (authStore.isAdmin ? 1040 : 900));
const tableThemeOverrides = { borderColor: 'var(--th-line)' };

const { columns, data, loading, pagination, mobilePagination, getData } = useNaivePaginatedTable<
  WorklogListResponse,
  Api.Worklog.Item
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
      isAdmin: authStore.isAdmin,
      canWrite: authStore.canWrite,
      rowNumberOf,
      onEdit: openEdit,
      onRemove: remove
    }),
  paginationProps: { pageSizes: [10, 20, 50, 100] }
});

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;

  return (page - 1) * pageSize + rowIndex + 1;
}

async function loadSummary() {
  const { data: summaryData } = await fetchWorklogSummary(filters.value);

  summary.value = summaryData;
}

async function refresh() {
  await loadSummary();
  await getData();
}

async function exportCsv() {
  const { blob, filename } = await exportWorklogs(filters.value);

  if (!blob || !filename) {
    window.$message?.error('导出失败');
    return;
  }

  downloadBlob(blob, filename);
}

function resetFilters() {
  month.value = currentMonth;
  projectId.value = null;
  userId.value = currentUserId;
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

watch(
  [month, projectId, userId],
  async () => {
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
      <WorklogFilterBar
        v-model:month="month"
        v-model:project-id="projectId"
        v-model:user-id="userId"
        :month-options="monthOptions"
        :project-options="metaStore.projectOptions"
        :user-options="metaStore.userOptions"
        :is-admin="authStore.isAdmin"
        :can-reset="canReset"
        :can-export="Boolean(pagination.itemCount)"
        :can-write="authStore.canWrite"
        @reset="resetFilters"
        @export="exportCsv"
        @create="openCreate"
      />

      <WorklogOverview
        :summary="summary"
        :period-label="periodLabel"
        :selected-project-label="selectedProjectLabel"
        :selected-user-label="selectedUserLabel"
        :overview-title="overviewTitle"
        :total-days-label="totalDaysLabel"
      />

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="mb-9px flex shrink-0 items-baseline gap-8px">
          <h2 class="m-0 text-13px font-600 text-ink">工时明细</h2>
          <span class="text-11px text-muted">共 {{ pagination.itemCount }} 笔</span>
          <span class="ml-auto hidden text-11px text-muted sm:inline">工时单位为人天，支持 0.5 半日</span>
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
            :scroll-x="scrollX"
            :pagination="false"
            :row-key="row => row.id"
            :columns="columns"
            :theme-overrides="tableThemeOverrides"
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
  </div>
</template>

<style src="./modules/worklog-theme.css"></style>
