<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import type { FlatResponseData } from '@sa/axios';
import { useBoolean } from '@sa/hooks';
import { useDocumentVisibility, useEventListener, useIntervalFn } from '@vueuse/core';
import {
  fetchLibraryDocuments,
  fetchPendingLibraryUploads,
  recycleLibraryDocument,
  restoreLibraryDocument
} from '@/service/api';
import { LIBRARY_CATEGORIES } from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import LibraryFilters from './modules/library-filters.vue';
import { createLibraryFilters } from './modules/library-filter';
import type { LibraryFilterState } from './modules/library-filter';
import PendingUploadDrawer from './modules/pending-upload-drawer.vue';
import { createLibraryColumns } from './modules/table-columns';

type LibraryView = 'active' | 'trash';
type LibraryListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Library.Document>>;

const route = useRoute();
const router = useRouter();
const metaStore = useMetaStore();
const { bool: uploadVisible, setTrue: openUpload } = useBoolean();
const { bool: pendingVisible, setTrue: openPending } = useBoolean();

const view = ref<LibraryView>('active');
const filters = reactive<LibraryFilterState>(createLibraryFilters());
const checkedIds = ref<number[]>([]);
const pendingCount = ref(0);
const batchPending = ref(false);
const previewVisible = ref(false);
const previewDocumentId = ref<number | null>(null);
const previewVersionId = ref<number | null>(null);
const documentVisibility = useDocumentVisibility();
let autoReloadEnabled = false;
let filterTimer: ReturnType<typeof setTimeout> | undefined;
let pendingLoading = false;
let lastPendingLoadedAt = 0;

const PENDING_REFRESH_MIN_GAP_MS = 20 * 1000;
const PENDING_REFRESH_INTERVAL_MS = 60 * 1000;

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const canReset = computed(
  () => Boolean(filters.keyword.trim() || filters.project_id !== null || filters.category !== null)
);
const activePendingText = computed(() =>
  pendingCount.value ? `待处理 ${pendingCount.value}` : '处理队列已清空'
);

const { columns, data, loading, pagination, mobilePagination, getData, getDataByPage } =
  useNaivePaginatedTable<LibraryListResponse, Api.Library.Document>({
    api: (): Promise<LibraryListResponse> =>
      fetchLibraryDocuments({
        keyword: filters.keyword.trim() || undefined,
        project_id: filters.project_id,
        category: filters.category,
        deleted: view.value === 'trash',
        page: pagination.page,
        pageSize: pagination.pageSize
      }),
    transform: pageResultTransform,
    immediate: false,
    columns: () =>
      createLibraryColumns({
        deleted: view.value === 'trash',
        rowNumberOf,
        onOpen: openDetail,
        onOpenLinks: openLinks,
        onPreview: openPreview,
        onRecycle: recycleOne,
        onRestore: restoreOne
      }),
    paginationProps: { pageSizes: [10, 20, 50, 100] }
  });

interface LibraryQueryState {
  view: LibraryView;
  keyword: string;
  projectId: number | null;
  category: string | null;
}

function currentQueryState(): LibraryQueryState {
  return {
    view: view.value,
    keyword: filters.keyword.trim(),
    projectId: filters.project_id,
    category: filters.category
  };
}

const queryKey = computed(() => JSON.stringify(currentQueryState()));

function routeQueryState(): LibraryQueryState {
  const query = route.query;
  const parsedProjectId = typeof query.project_id === 'string' ? Number(query.project_id) : null;
  const projectId =
    parsedProjectId !== null && Number.isInteger(parsedProjectId) && parsedProjectId > 0
      ? parsedProjectId
      : null;
  const rawCategory = typeof query.category === 'string' ? query.category : null;
  const category =
    rawCategory !== null && LIBRARY_CATEGORIES.some(item => item.value === rawCategory)
      ? rawCategory
      : null;

  return {
    view: query.view === 'trash' ? 'trash' : 'active',
    keyword: typeof query.q === 'string' ? query.q : '',
    projectId,
    category
  };
}

const routeQueryKey = computed(() => JSON.stringify(routeQueryState()));

function applyRouteQuery() {
  const state = routeQueryState();
  view.value = state.view;
  filters.keyword = state.keyword;
  filters.project_id = state.projectId;
  filters.category = state.category;
}

function buildRouteQuery() {
  const state = currentQueryState();
  const query: Record<string, string> = {};

  if (state.view === 'trash') query.view = 'trash';
  if (state.keyword) query.q = state.keyword;
  if (state.projectId !== null) query.project_id = String(state.projectId);
  if (state.category) query.category = state.category;

  return query;
}

watch(queryKey, () => {
  if (!autoReloadEnabled || route.name !== 'records_library') return;
  clearTimeout(filterTimer);
  filterTimer = setTimeout(() => {
    checkedIds.value = [];
    void router.replace({ name: 'records_library', query: buildRouteQuery() });
    void getDataByPage(1);
  }, 220);
});

watch(routeQueryKey, () => {
  if (
    !autoReloadEnabled ||
    route.name !== 'records_library' ||
    routeQueryKey.value === queryKey.value
  ) {
    return;
  }
  applyRouteQuery();
});

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 20 } = pagination;
  return (page - 1) * pageSize + rowIndex + 1;
}

function rowKey(row: Api.Library.Document) {
  return row.id;
}

function updateCheckedIds(keys: Array<string | number>) {
  checkedIds.value = keys as number[];
}

function openDetail(document: Api.Library.Document) {
  router.push({ name: 'library', params: { id: document.id } });
}

function openLinks(document: Api.Library.Document) {
  router.push({ name: 'library', params: { id: document.id }, hash: '#library-links' });
}

function openPreview(document: Api.Library.Document) {
  previewDocumentId.value = document.id;
  previewVersionId.value = document.current_version_id ?? document.current_version?.id ?? null;
  previewVisible.value = true;
}

function switchView(next: LibraryView) {
  checkedIds.value = [];
  view.value = next;
}

function resetFilters() {
  Object.assign(filters, createLibraryFilters());
}

async function refresh() {
  checkedIds.value = [];
  await Promise.all([getDataByPage(1), loadPendingCount({ reloadOnDecrease: false })]);
}

async function loadPendingCount(options: { reloadOnDecrease?: boolean } = {}) {
  if (pendingLoading) return;

  const { reloadOnDecrease = true } = options;
  const previousCount = pendingCount.value;
  pendingLoading = true;
  try {
    const { data: uploads, error } = await fetchPendingLibraryUploads();
    if (error) return;

    const nextCount = uploads?.length ?? 0;
    pendingCount.value = nextCount;
    lastPendingLoadedAt = Date.now();

    // 有上传从队列消失，说明已经归档或失败，列表需要同步最新资料。
    if (reloadOnDecrease && autoReloadEnabled && nextCount < previousCount) {
      checkedIds.value = [];
      await getDataByPage(1);
    }
  } finally {
    pendingLoading = false;
  }
}

function refreshPendingIfStale() {
  if (!autoReloadEnabled || pendingLoading) return;
  if (Date.now() - lastPendingLoadedAt < PENDING_REFRESH_MIN_GAP_MS) return;
  void loadPendingCount();
}

function recycleOne(document: Api.Library.Document) {
  window.$dialog?.warning({
    title: '移入回收站',
    content: `确认将「${document.title}」移入回收站？关联的台账记录不会被删除。`,
    positiveText: '移入回收站',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await recycleLibraryDocument(document.id);
      if (error) return;

      window.$message?.success('已移入回收站');
      await refresh();
    }
  });
}

function restoreOne(document: Api.Library.Document) {
  window.$dialog?.warning({
    title: '恢复资料',
    content: `确认恢复「${document.title}」？历史版本和台账关联都会保留。`,
    positiveText: '恢复资料',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreLibraryDocument(document.id);
      if (error) return;

      window.$message?.success('资料已恢复');
      await refresh();
    }
  });
}

function batchRecycle() {
  if (!checkedIds.value.length || batchPending.value) return;

  const ids = [...checkedIds.value];
  window.$dialog?.warning({
    title: '批量移入回收站',
    content: `确认将选中的 ${ids.length} 份资料移入回收站？历史版本和台账关联都会保留。`,
    positiveText: '移入回收站',
    negativeText: '取消',
    onPositiveClick: async () => {
      batchPending.value = true;
      try {
        const results = await Promise.allSettled(ids.map(id => recycleLibraryDocument(id)));
        const success = results.filter(
          result => result.status === 'fulfilled' && !result.value.error
        ).length;
        window.$message?.success(`已移入回收站 ${success} 份`);
        await refresh();
      } finally {
        batchPending.value = false;
      }
    }
  });
}

function batchRestore() {
  if (!checkedIds.value.length || batchPending.value) return;

  const ids = [...checkedIds.value];
  window.$dialog?.warning({
    title: '批量恢复资料',
    content: `确认恢复选中的 ${ids.length} 份资料？`,
    positiveText: '恢复资料',
    negativeText: '取消',
    onPositiveClick: async () => {
      batchPending.value = true;
      try {
        const results = await Promise.allSettled(ids.map(id => restoreLibraryDocument(id)));
        const success = results.filter(
          result => result.status === 'fulfilled' && !result.value.error
        ).length;
        window.$message?.success(`已恢复 ${success} 份资料`);
        await refresh();
      } finally {
        batchPending.value = false;
      }
    }
  });
}

async function handleUploaded() {
  await refresh();
}

useEventListener(window, 'focus', refreshPendingIfStale);
watch(documentVisibility, value => {
  if (value === 'visible') refreshPendingIfStale();
});
useIntervalFn(() => {
  if (documentVisibility.value === 'visible' && pendingCount.value > 0) void loadPendingCount();
}, PENDING_REFRESH_INTERVAL_MS);

onMounted(async () => {
  applyRouteQuery();
  await metaStore.load();
  await Promise.all([getData(), loadPendingCount({ reloadOnDecrease: false })]);
  autoReloadEnabled = true;
});

onBeforeUnmount(() => clearTimeout(filterTimer));
</script>

<template>
  <div class="flex min-h-0 flex-1 flex-col">
    <section class="card flex min-h-0 flex-1 flex-col">
      <div class="flex flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NRadioGroup :value="view" size="small" @update:value="switchView">
          <NRadioButton value="active">资料库</NRadioButton>
          <NRadioButton value="trash">回收站</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">
          {{ view === 'active' ? '资料按逻辑文档管理，上传相近版本会自动归并' : '回收站中的资料仍保留版本和引用关系' }}
        </span>
        <span class="text-11px tabular-nums text-muted">共 {{ pagination.itemCount }} 份</span>
        <button
          type="button"
          class="inline-flex cursor-pointer items-center gap-5px border-0 bg-transparent p-0 text-12px text-muted hover:text-primary"
          @click="openPending"
        >
          <span class="h-6px w-6px rd-full" :class="pendingCount ? 'bg-warn' : 'bg-success'" />
          {{ activePendingText }}
        </button>
        <div class="grid w-full grid-cols-2 gap-8px sm:ml-auto sm:flex sm:w-auto sm:flex-wrap sm:items-center">
          <NButton
            v-if="view === 'active'"
            size="small"
            type="primary"
            class="max-sm:w-full sm:min-w-92px"
            @click="openUpload"
          >
            <template #icon><SvgIcon icon="mdi:cloud-upload-outline" /></template>
            上传资料
          </NButton>
          <NButton
            size="small"
            :type="view === 'trash' ? 'success' : 'error'"
            class="max-sm:w-full sm:min-w-92px"
            :disabled="!checkedIds.length"
            :loading="batchPending"
            @click="view === 'trash' ? batchRestore() : batchRecycle()"
          >
            <template #icon>
              <SvgIcon :icon="view === 'trash' ? 'mdi:restore' : 'mdi:trash-can-outline'" />
            </template>
            {{ view === 'trash' ? '恢复' : '删除' }}{{ checkedIds.length ? ` ${checkedIds.length}` : '' }}
          </NButton>
        </div>
      </div>

      <LibraryFilters
        :filters="filters"
        :can-reset="canReset"
        @patch="patch => Object.assign(filters, patch)"
        @reset="resetFilters"
      />

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-12px">
        <div class="min-h-260px flex-1 overflow-hidden rd-8px border border-line">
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
            :checked-row-keys="checkedIds"
            :row-key="rowKey"
            :scroll-x="1220"
            @update:checked-row-keys="updateCheckedIds"
          >
            <template #empty>
              <div class="flex flex-col items-center gap-8px px-20px py-62px text-center">
                <SvgIcon
                  :icon="view === 'trash' ? 'mdi:delete-empty-outline' : 'mdi:bookshelf'"
                  class="text-32px text-muted"
                />
                <p class="m-0 text-13px font-550 text-ink">
                  {{ view === 'trash' ? '回收站里还没有资料' : '资料库还是空的' }}
                </p>
                <p class="m-0 max-w-420px text-11px leading-relaxed text-muted">
                  {{
                    view === 'trash'
                      ? '移入回收站的资料会在这里保留，可随时恢复。'
                      : '上传需求文档、设计资料、会议纪要或验收材料，系统会自动生成预览、检索文本和版本记录。'
                  }}
                </p>
                <NButton v-if="view === 'active'" size="small" type="primary" class="mt-4px" @click="openUpload">
                  上传第一份资料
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

    <LibraryUploadDialog v-model:visible="uploadVisible" @uploaded="handleUploaded" />
    <LibraryPreviewDialog
      v-model:visible="previewVisible"
      :document-id="previewDocumentId"
      :version-id="previewVersionId"
    />
    <PendingUploadDrawer v-model:visible="pendingVisible" @changed="refresh" />
  </div>
</template>

<style scoped>
:deep(.n-data-table-th .n-data-table-th__title-wrapper) {
  justify-content: center;
}
</style>
