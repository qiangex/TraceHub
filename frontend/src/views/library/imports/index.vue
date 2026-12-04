<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useDocumentVisibility, useIntervalFn } from '@vueuse/core';
import type { DataTableSortState } from 'naive-ui';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import {
  fetchLibraryImportOptions,
  fetchLibraryImportTaskStats,
  fetchLibraryImportTasks,
  retryLibraryImportTask
} from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { useAuth } from '@/hooks/business/use-auth';
import { useQueryEnum } from '@/hooks/common/route-query';
import { PERM_IMPORT_ADD, PERM_IMPORT_COMMIT, PERM_IMPORT_RETRY } from '@/constants/permissions';
import ImportCreateDialog from './components/import-create-dialog.vue';
import ImportTaskDrawer from './components/import-task-drawer.vue';
import { createImportTaskColumns } from './modules/import-task-columns';
import type { ImportTaskSortField } from './modules/import-task-columns';

type ImportListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.LibraryImportTask.Task>>;

const route = useRoute();
const router = useRouter();
const metaStore = useMetaStore();
const { hasAuth } = useAuth();
const { bool: createVisible, setTrue: showCreate } = useBoolean();
const documentVisibility = useDocumentVisibility();

const options = ref<Api.LibraryImport.Options | null>(null);
const optionsLoading = ref(true);
const optionsError = ref(false);
const stats = ref<Api.LibraryImportTask.Stats>({
  total: 0,
  running: 0,
  awaiting: 0,
  completed: 0,
  failed: 0
});
const statsLoaded = ref(false);
const listError = ref(false);
const taskDrawerVisible = ref(false);
const activeTaskId = ref<number | null>(null);
const retryingTaskId = ref<number | null>(null);
const autoReloadEnabled = ref(false);
const checkedIds = ref<number[]>([]);
const sortState = ref<{ field: ImportTaskSortField; order: 'ascend' | 'descend' } | null>(null);
const filters = reactive<{
  keyword: string;
  project_id: number | null;
  batch_id: string;
}>({
  keyword: '',
  project_id: null,
  batch_id: ''
});
const view = useQueryEnum('view', ['all', 'active', 'awaiting', 'completed', 'failed'] as const, 'all');
let filterTimer: ReturnType<typeof setTimeout> | undefined;
let listRequestSequence = 0;

const canCreateImport = computed(() => hasAuth(PERM_IMPORT_ADD));
const canRetryImport = computed(() => hasAuth(PERM_IMPORT_RETRY));
const canCommitImport = computed(() => hasAuth(PERM_IMPORT_COMMIT));

type ViewTone = 'primary' | 'warn' | 'success' | 'error';
const viewOptions: Array<{
  label: string;
  value: Api.LibraryImportTask.View;
  count: () => number;
  icon: string;
  tone: ViewTone;
}> = [
  { label: '全部', value: 'all', count: () => stats.value.total, icon: 'mdi:tray-full', tone: 'primary' },
  {
    label: '进行中',
    value: 'active',
    count: () => stats.value.running,
    icon: 'mdi:progress-clock',
    tone: 'primary'
  },
  {
    label: '待核对',
    value: 'awaiting',
    count: () => stats.value.awaiting,
    icon: 'mdi:clipboard-check-outline',
    tone: 'warn'
  },
  {
    label: '已完成',
    value: 'completed',
    count: () => stats.value.completed,
    icon: 'mdi:check-decagram-outline',
    tone: 'success'
  },
  {
    label: '失败',
    value: 'failed',
    count: () => stats.value.failed,
    icon: 'mdi:alert-circle-outline',
    tone: 'error'
  }
];
const viewFilterOptions: Array<{ label: string; value: Api.LibraryImportTask.View }> = viewOptions.map(item => ({
  label: item.label,
  value: item.value
}));

const { columns, data, loading, pagination, getData, getDataByPage } = useNaivePaginatedTable<
  ImportListResponse,
  Api.LibraryImportTask.Task
>({
  api: async (): Promise<ImportListResponse> => {
    const sequence = ++listRequestSequence;
    const response = await fetchLibraryImportTasks({
      view: view.value,
      keyword: filters.keyword.trim() || undefined,
      project_id: filters.project_id,
      batch_id: filters.batch_id || undefined,
      sort: currentSort(),
      page: pagination.page,
      pageSize: pagination.pageSize
    });
    if (sequence === listRequestSequence) listError.value = Boolean(response.error);
    return response;
  },
  transform: pageResultTransform,
  immediate: false,
  columns: () =>
    createImportTaskColumns({
      rowNumberOf,
      sortOrderOf,
      onOpen: openTask,
      onRetry: task => requestRetry(task.id),
      canRetry: task => canRetryImport.value && task.status === 'failed' && task.version_id != null && task.document_id != null,
      retrying: () => retryingTaskId.value !== null
    }),
  paginationProps: { pageSizes: [10, 20, 50, 100] }
});

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

const queryKey = computed(() =>
  JSON.stringify({
    view: view.value,
    keyword: filters.keyword.trim(),
    projectId: filters.project_id,
    batchId: filters.batch_id
  })
);
const hasSearchFilters = computed(() =>
  Boolean(filters.keyword.trim() || filters.project_id !== null || filters.batch_id)
);
const hasFilters = computed(() => hasSearchFilters.value || view.value !== 'all');
const currentBatchLabel = computed(() => (filters.batch_id ? filters.batch_id.slice(-8) : ''));
const emptyState = computed(() => {
  if (hasSearchFilters.value) {
    return {
      icon: 'mdi:filter-off-outline',
      title: '没有匹配的导入任务',
      description: '当前搜索、项目或批次条件下没有结果，清除筛选后再试。',
      actionLabel: '清除筛选',
      action: 'reset' as const
    };
  }

  if (view.value === 'failed') {
    return {
      icon: 'mdi:shield-check-outline',
      title: '没有失败任务',
      description: '最近没有解析或生成失败的任务，可以查看全部任务继续确认。',
      actionLabel: '查看全部任务',
      action: 'all' as const
    };
  }

  if (view.value === 'active') {
    return {
      icon: 'mdi:progress-clock',
      title: '没有进行中的任务',
      description: '当前没有排队、解析或生成中的任务。',
      actionLabel: '查看全部任务',
      action: 'all' as const
    };
  }

  if (view.value === 'awaiting') {
    return {
      icon: 'mdi:clipboard-check-outline',
      title: '没有待核对的草稿',
      description: '解析完成后会进入这里，核对草稿后再生成台账记录。',
      actionLabel: '查看全部任务',
      action: 'all' as const
    };
  }

  if (view.value === 'completed') {
    return {
      icon: 'mdi:check-decagram-outline',
      title: '还没有已完成的任务',
      description: '草稿核对并生成记录后，任务会在这里留档。',
      actionLabel: '查看全部任务',
      action: 'all' as const
    };
  }

  return {
    icon: 'mdi:file-import-outline',
    title: '还没有导入任务',
    description: '从资料库选择已处理完成的资料版本，解析草稿、失败原因和生成记录都会在这里留档。',
    actionLabel: '选择资料导入',
    action: 'create' as const
  };
});

watch(queryKey, () => {
  if (!autoReloadEnabled.value) return;
  clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    checkedIds.value = [];
    void getDataByPage(1);
  }, 220);
});

watch(taskDrawerVisible, show => {
  if (show) return;
  if (route.name !== 'library_imports') return;
  const query = { ...route.query };
  delete query.task_id;
  if (query.task_id !== route.query.task_id) {
    void router.replace({ name: 'library_imports', query });
  }
});

function taskRowKey(row: Api.LibraryImportTask.Task) {
  return row.id;
}

function updateCheckedIds(keys: Array<string | number>) {
  checkedIds.value = keys as number[];
}

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;
  return (page - 1) * pageSize + rowIndex + 1;
}

function currentSort(): Api.LibraryImportTask.Sort {
  if (!sortState.value) return '-created_at';
  return `${sortState.value.order === 'descend' ? '-' : ''}${sortState.value.field}`;
}

function sortOrderOf(field: ImportTaskSortField): 'ascend' | 'descend' | false {
  return sortState.value?.field === field ? sortState.value.order : false;
}

function handleSorter(payload: DataTableSortState | DataTableSortState[] | null) {
  const sorter = Array.isArray(payload) ? payload[0] : payload;
  const field = sorter?.columnKey as ImportTaskSortField | undefined;
  if (!field || !['document_title', 'created_at'].includes(field)) return;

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

function resetFilters() {
  const hadBatch = Boolean(filters.batch_id);
  filters.keyword = '';
  filters.project_id = null;
  view.value = 'all';
  if (hadBatch) clearBatchQuery();
}

function openCreate() {
  if (!canCreateImport.value) return;
  showCreate();
}

function openTask(task: Api.LibraryImportTask.Task) {
  activeTaskId.value = task.id;
  taskDrawerVisible.value = true;
  void router.replace({
    name: 'library_imports',
    query: {
      ...(view.value !== 'all' ? { view: view.value } : {}),
      ...(filters.batch_id ? { batch_id: filters.batch_id } : {}),
      task_id: String(task.id)
    }
  });
}

function openTaskById(taskId: number) {
  activeTaskId.value = taskId;
  taskDrawerVisible.value = true;
}

function clearBatchQuery() {
  if (!filters.batch_id) return;
  filters.batch_id = '';
  const query = { ...route.query };
  delete query.batch_id;
  delete query.task_id;
  void router.replace({ name: 'library_imports', query });
}

async function loadStats() {
  const { data: statsData, error } = await fetchLibraryImportTaskStats();
  if (!error && statsData) {
    stats.value = statsData;
    statsLoaded.value = true;
  }
}

async function refresh() {
  await Promise.all([getData(), loadStats()]);
}

function requestRetry(taskId: number, onAccepted?: () => Promise<void>) {
  if (!canRetryImport.value || retryingTaskId.value !== null) return;

  window.$dialog?.warning({
    title: '重新解析',
    content: '将重新读取来源版本并生成一份新草稿。',
    positiveText: '重新解析',
    negativeText: '取消',
    onPositiveClick: async () => {
      if (retryingTaskId.value !== null) return false;
      retryingTaskId.value = taskId;
      try {
        const { error } = await retryLibraryImportTask(taskId);
        if (error) return false;
        window.$message?.success('已重新加入解析队列');
        await Promise.all([refresh(), onAccepted?.()]);
        return true;
      } finally {
        retryingTaskId.value = null;
      }
    }
  });
}

async function handleCreated(result: Api.LibraryImportTask.BatchCreateResult) {
  view.value = 'all';
  filters.batch_id = result.batch_id;
  const firstTask = result.tasks[0];
  await router.replace({
    name: 'library_imports',
    query: {
      batch_id: result.batch_id,
      ...(firstTask ? { task_id: String(firstTask.id) } : {})
    }
  });
  if (firstTask) openTaskById(firstTask.id);
  await Promise.all([getDataByPage(1), loadStats()]);
}

function handleEmptyAction(action: 'create' | 'reset' | 'all') {
  if (action === 'create') {
    openCreate();
    return;
  }

  if (action === 'reset') {
    resetFilters();
    return;
  }

  view.value = 'all';
}

async function loadOptions() {
  optionsLoading.value = true;
  optionsError.value = false;
  try {
    const { data: optionsData, error } = await fetchLibraryImportOptions();
    options.value = optionsData;
    optionsError.value = Boolean(error) || !optionsData;
  } finally {
    optionsLoading.value = false;
  }
}

useIntervalFn(() => {
  if (documentVisibility.value !== 'visible' || !stats.value.running) return;
  void refresh();
}, 2200);

onMounted(async () => {
  const batchId = typeof route.query.batch_id === 'string' ? route.query.batch_id : '';
  const taskId = typeof route.query.task_id === 'string' ? Number(route.query.task_id) : 0;
  if (batchId) filters.batch_id = batchId;
  if (taskId > 0) {
    activeTaskId.value = taskId;
    taskDrawerVisible.value = true;
  }

  await Promise.all([metaStore.load(), loadOptions()]);
  await Promise.all([getData(), loadStats()]);
  autoReloadEnabled.value = true;
});

onBeforeUnmount(() => clearTimeout(filterTimer));
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-12px">
    <section class="grid grid-cols-5 gap-8px" aria-label="导入任务统计">
      <div v-for="item in viewOptions" :key="item.value" class="card-pad flex items-center gap-10px">
        <span
          class="grid h-32px w-32px shrink-0 place-items-center rd-9px"
          :class="{
            'bg-error/10 text-error': item.tone === 'error',
            'bg-warn/10 text-warn': item.tone === 'warn',
            'bg-success/10 text-success': item.tone === 'success',
            'bg-primary-soft text-primary': item.tone === 'primary'
          }"
        >
          <SvgIcon :icon="item.icon" class="text-17px" />
        </span>
        <span class="min-w-0">
          <span class="block text-11px text-muted">{{ item.label }}</span>
          <strong class="block text-19px tabular-nums text-ink">
            {{ statsLoaded ? item.count() : '—' }}
          </strong>
        </span>
      </div>
    </section>

    <section class="card flex min-h-0 flex-1 flex-col">
      <div class="flex flex-wrap items-center gap-8px border-b border-line px-16px py-11px">
        <div class="w-280px shrink-0">
          <NInput v-model:value="filters.keyword" clearable size="small" placeholder="搜索资料名称、来源文件或批次">
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <NSelect
          v-model:value="view"
          size="small"
          class="w-140px shrink-0"
          :options="viewFilterOptions"
          placeholder="全部状态"
          aria-label="状态"
        />
        <NSelect
          v-model:value="filters.project_id"
          clearable
          filterable
          size="small"
          class="w-180px shrink-0"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
          aria-label="项目"
        />
        <NButton size="small" secondary :disabled="!hasFilters" @click="resetFilters">
          <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
          重置
        </NButton>
        <div
          v-if="filters.batch_id"
          class="flex items-center gap-6px rd-full border border-primary/25 bg-primary-soft px-9px py-4px text-11px text-primary"
        >
          <SvgIcon icon="mdi:layers-triple-outline" />
          批次 {{ currentBatchLabel }}
          <button
            type="button"
            class="cursor-pointer border-0 bg-transparent p-0 text-primary hover:text-primary-hover"
            @click="clearBatchQuery"
          >
            查看全部
          </button>
        </div>
        <div class="ml-auto flex flex-wrap items-center gap-8px">
          <span v-if="checkedIds.length" class="text-11px text-primary">已选 {{ checkedIds.length }} 项</span>
          <span v-if="stats.running" class="inline-flex items-center gap-5px text-11px text-primary">
            <SvgIcon icon="mdi:autorenew" class="animate-spin" />
            {{ stats.running }} 个进行中，列表自动刷新
          </span>
          <NButton v-if="canCreateImport" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:file-import-outline" /></template>
            批量导入
          </NButton>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-12px">
        <PageError
          v-if="listError && !data.length"
          class="flex-1"
          title="导入任务加载失败"
          message="没有拿到任务列表，请检查后端服务后重试。"
          @retry="refresh"
        />

        <template v-else>
          <div class="min-h-280px flex-1 overflow-hidden rd-8px border border-line">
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
              :row-key="taskRowKey"
              :checked-row-keys="checkedIds"
              :scroll-x="tableScrollX"
              @update:sorter="handleSorter"
              @update:checked-row-keys="updateCheckedIds"
            >
              <template #empty>
                <div class="flex flex-col items-center gap-8px px-20px py-62px text-center">
                  <SvgIcon :icon="emptyState.icon" class="text-32px text-muted" />
                  <p class="m-0 text-13px font-550 text-ink">{{ emptyState.title }}</p>
                  <p class="m-0 max-w-440px text-11px leading-relaxed text-muted">
                    {{ emptyState.description }}
                  </p>
                  <NButton
                    v-if="emptyState.action !== 'create' || canCreateImport"
                    size="small"
                    type="primary"
                    class="mt-4px"
                    @click="handleEmptyAction(emptyState.action)"
                  >
                    {{ emptyState.actionLabel }}
                  </NButton>
                </div>
              </template>
            </NDataTable>
          </div>

          <div v-if="pagination.itemCount" class="mt-12px flex shrink-0 justify-end">
            <NPagination v-bind="pagination" />
          </div>
        </template>
      </div>
    </section>

    <ImportCreateDialog
      v-if="canCreateImport"
      v-model:visible="createVisible"
      :options="options"
      :options-loading="optionsLoading"
      :options-error="optionsError"
      :default-project-id="filters.project_id"
      @created="handleCreated"
      @retry-options="loadOptions"
    />
    <ImportTaskDrawer
      v-model:visible="taskDrawerVisible"
      :task-id="activeTaskId"
      :can-retry="canRetryImport"
      :retrying="retryingTaskId === activeTaskId && retryingTaskId !== null"
      :request-retry="requestRetry"
      :can-commit="canCommitImport"
      @changed="refresh"
    />
  </div>
</template>
