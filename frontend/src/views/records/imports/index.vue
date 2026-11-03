<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { useDocumentVisibility, useIntervalFn } from '@vueuse/core';
import {
  fetchImportOptions,
  fetchImportTaskStats,
  fetchImportTasks
} from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import ImportCreateDialog from './modules/import-create-dialog.vue';
import ImportTaskDrawer from './modules/import-task-drawer.vue';
import { createImportTaskColumns } from './modules/task-columns';

type ImportListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.ImportTask.Task>>;

const route = useRoute();
const router = useRouter();
const metaStore = useMetaStore();
const { bool: uploadVisible, setTrue: openUpload } = useBoolean();
const { bool: createVisible, setTrue: openCreate } = useBoolean();
const documentVisibility = useDocumentVisibility();

const options = ref<Api.Document.Options | null>(null);
const optionsLoading = ref(true);
const stats = ref<Api.ImportTask.Stats>({
  total: 0,
  running: 0,
  awaiting: 0,
  completed: 0,
  failed: 0
});
const taskDrawerVisible = ref(false);
const activeTaskId = ref<number | null>(null);
const autoReloadEnabled = ref(false);
const filters = reactive<{
  view: Api.ImportTask.View;
  keyword: string;
  project_id: number | null;
  batch_id: string;
}>({
  view: 'all',
  keyword: '',
  project_id: null,
  batch_id: ''
});
let filterTimer: ReturnType<typeof setTimeout> | undefined;

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const viewOptions: Array<{ label: string; value: Api.ImportTask.View; count: () => number }> = [
  { label: '全部', value: 'all', count: () => stats.value.total },
  { label: '进行中', value: 'active', count: () => stats.value.running },
  { label: '待核对', value: 'awaiting', count: () => stats.value.awaiting },
  { label: '已完成', value: 'completed', count: () => stats.value.completed },
  { label: '失败', value: 'failed', count: () => stats.value.failed }
];

const { columns, data, loading, pagination, mobilePagination, getData, getDataByPage } =
  useNaivePaginatedTable<ImportListResponse, Api.ImportTask.Task>({
    api: (): Promise<ImportListResponse> =>
      fetchImportTasks({
        view: filters.view,
        keyword: filters.keyword.trim() || undefined,
        project_id: filters.project_id,
        batch_id: filters.batch_id || undefined,
        page: pagination.page,
        pageSize: pagination.pageSize
      }),
    transform: pageResultTransform,
    immediate: false,
    columns: () => createImportTaskColumns({ onOpen: openTask }),
    paginationProps: { pageSizes: [10, 20, 50, 100] }
  });

const queryKey = computed(() =>
  JSON.stringify({
    view: filters.view,
    keyword: filters.keyword.trim(),
    projectId: filters.project_id,
    batchId: filters.batch_id
  })
);
const hasFilters = computed(
  () => Boolean(filters.keyword.trim() || filters.project_id !== null || filters.batch_id)
);
const currentBatchLabel = computed(() =>
  filters.batch_id ? filters.batch_id.slice(-8) : ''
);

watch(queryKey, () => {
  if (!autoReloadEnabled.value) return;
  clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    void getDataByPage(1);
  }, 220);
});

watch(taskDrawerVisible, show => {
  if (show) return;
  if (route.name !== 'records_imports') return;
  const query = { ...route.query };
  delete query.task_id;
  if (query.task_id !== route.query.task_id) {
    void router.replace({ name: 'records_imports', query });
  }
});

function setView(view: Api.ImportTask.View) {
  filters.view = view;
}

function taskRowKey(row: Api.ImportTask.Task) {
  return row.id;
}

function resetFilters() {
  const hadBatch = Boolean(filters.batch_id);
  filters.keyword = '';
  filters.project_id = null;
  filters.view = 'all';
  if (hadBatch) clearBatchQuery();
}

function openTask(task: Api.ImportTask.Task) {
  activeTaskId.value = task.id;
  taskDrawerVisible.value = true;
  void router.replace({
    name: 'records_imports',
    query: {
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
  void router.replace({ name: 'records_imports', query });
}

async function loadStats() {
  const { data: statsData, error } = await fetchImportTaskStats();
  if (!error && statsData) stats.value = statsData;
}

async function refresh() {
  await Promise.all([getData(), loadStats()]);
}

async function handleCreated(result: Api.ImportTask.BatchCreateResult) {
  filters.view = 'all';
  filters.batch_id = result.batch_id;
  const firstTask = result.tasks[0];
  await router.replace({
    name: 'records_imports',
    query: {
      batch_id: result.batch_id,
      ...(firstTask ? { task_id: String(firstTask.id) } : {})
    }
  });
  if (firstTask) openTaskById(firstTask.id);
  await Promise.all([getDataByPage(1), loadStats()]);
}

async function handleUploaded() {
  await loadStats();
}

function handleTaskChanged() {
  void refresh();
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

  const [, optionsRes] = await Promise.all([metaStore.load(), fetchImportOptions()]);
  options.value = optionsRes.data;
  optionsLoading.value = false;
  await Promise.all([getData(), loadStats()]);
  autoReloadEnabled.value = true;
});
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col gap-12px">
    <section class="grid grid-cols-2 gap-8px xl:grid-cols-5">
      <button
        v-for="item in viewOptions"
        :key="item.value"
        type="button"
        class="card-pad flex cursor-pointer items-center gap-10px border text-left transition-colors"
        :class="filters.view === item.value ? 'border-primary/55 bg-primary-soft' : 'hover:bg-sunken'"
        @click="setView(item.value)"
      >
        <span
          class="grid h-32px w-32px shrink-0 place-items-center rd-9px"
          :class="
            item.value === 'failed'
              ? 'bg-error/10 text-error'
              : item.value === 'awaiting'
                ? 'bg-warn/10 text-warn'
                : item.value === 'completed'
                  ? 'bg-success/10 text-success'
                  : 'bg-primary-soft text-primary'
          "
        >
          <SvgIcon
            :icon="
              item.value === 'failed'
                ? 'mdi:alert-circle-outline'
                : item.value === 'awaiting'
                  ? 'mdi:clipboard-check-outline'
                  : item.value === 'completed'
                    ? 'mdi:check-decagram-outline'
                    : item.value === 'active'
                      ? 'mdi:progress-clock'
                      : 'mdi:tray-full'
            "
            class="text-17px"
          />
        </span>
        <span class="min-w-0">
          <span class="block text-11px text-muted">{{ item.label }}</span>
          <strong class="block text-19px tabular-nums text-ink">{{ item.count() }}</strong>
        </span>
      </button>
    </section>

    <section class="card flex min-h-0 flex-1 flex-col">
      <div class="flex flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NRadioGroup :value="filters.view" size="small" @update:value="setView">
          <NRadioButton v-for="item in viewOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </NRadioButton>
        </NRadioGroup>
        <span class="text-11px text-muted">
          解析草稿、失败原因和生成记录都会保留
        </span>
        <div class="grid w-full grid-cols-2 gap-8px sm:ml-auto sm:flex sm:w-auto sm:flex-wrap">
          <NButton size="small" class="max-sm:w-full" @click="openUpload">
            <template #icon><SvgIcon icon="mdi:cloud-upload-outline" /></template>
            上传新资料
          </NButton>
          <NButton size="small" type="primary" class="max-sm:w-full" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:file-import-outline" /></template>
            批量导入
          </NButton>
        </div>
      </div>

      <div
        class="flex flex-nowrap items-center gap-8px border-b border-line px-16px py-11px lt-lg:flex-wrap"
      >
        <div class="w-280px shrink-0 max-sm:w-full">
          <NInput
            v-model:value="filters.keyword"
            clearable
            size="small"
            placeholder="搜索资料名称、来源文件或批次"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <NSelect
          v-model:value="filters.project_id"
          clearable
          filterable
          size="small"
          class="w-180px max-sm:w-full"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
        />
        <NButton size="small" secondary :disabled="!hasFilters" @click="resetFilters">
          <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
          重置
        </NButton>
        <div
          v-if="filters.batch_id"
          class="ml-auto flex items-center gap-6px rd-full border border-primary/25 bg-primary-soft px-9px py-4px text-11px text-primary"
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
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-12px">
        <div class="min-h-280px flex-1 overflow-hidden rd-8px border border-line">
          <NDataTable
            remote
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
            :columns="columns"
            :data="data"
            :loading="loading"
            :row-key="taskRowKey"
            :scroll-x="1110"
          >
            <template #empty>
              <div class="flex flex-col items-center gap-8px px-20px py-62px text-center">
                <SvgIcon
                  :icon="filters.view === 'failed' ? 'mdi:shield-check-outline' : 'mdi:file-import-outline'"
                  class="text-32px text-muted"
                />
                <p class="m-0 text-13px font-550 text-ink">
                  {{ filters.view === 'failed' ? '没有失败任务' : '还没有导入任务' }}
                </p>
                <p class="m-0 max-w-440px text-11px leading-relaxed text-muted">
                  {{
                    filters.view === 'failed'
                      ? '最近没有解析或生成失败的任务。'
                      : '从资料库选择资料版本批量导入，解析进度、草稿和生成记录都会在这里留档。'
                  }}
                </p>
                <NButton
                  v-if="!hasFilters"
                  size="small"
                  type="primary"
                  class="mt-4px"
                  @click="openCreate"
                >
                  选择资料导入
                </NButton>
              </div>
            </template>
          </NDataTable>
        </div>

        <div class="mt-12px flex shrink-0 justify-end">
          <NPagination v-bind="mobilePagination" />
        </div>
      </div>
    </section>

    <ImportCreateDialog
      v-model:visible="createVisible"
      :options="options"
      :options-loading="optionsLoading"
      :default-project-id="filters.project_id"
      @created="handleCreated"
    />
    <ImportTaskDrawer
      v-model:visible="taskDrawerVisible"
      :task-id="activeTaskId"
      @changed="handleTaskChanged"
    />
    <LibraryUploadDialog v-model:visible="uploadVisible" @uploaded="handleUploaded" />
  </div>
</template>
