<script setup lang="ts">
import { computed, h, onBeforeUnmount, ref, watch } from 'vue';
import { NButton, NTag } from 'naive-ui';
import { LIBRARY_IMPORT_STATUS_META, libraryCategoryLabel } from '@/constants/library';
import { createLibraryImportTasks, fetchLibraryDocuments } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

defineOptions({ name: 'ImportCreateDialog' });

const props = defineProps<{
  options: Api.LibraryImport.Options | null;
  optionsLoading: boolean;
  optionsError: boolean;
  defaultProjectId?: number | null;
}>();

const emit = defineEmits<{
  created: [result: Api.LibraryImportTask.BatchCreateResult];
  retryOptions: [];
}>();

const visible = defineModel<boolean>('visible', { required: true });
const metaStore = useMetaStore();

const keyword = ref('');
const projectId = ref<number | null>(null);
const documents = ref<Api.Library.Document[]>([]);
const total = ref(0);
const loading = ref(false);
const submitting = ref(false);
const uploadImportVisible = ref(false);
const checkedDocumentIds = ref<number[]>([]);
const mode = ref<Api.LibraryImport.Mode>('auto');
const defaultProjectId = ref<number | null>(props.defaultProjectId ?? null);
const assigneeId = ref<number | null>(null);
const createWorklogs = ref(true);
let loadTimer: ReturnType<typeof setTimeout> | undefined;
let requestSequence = 0;

const selectableDocuments = computed(() =>
  documents.value.filter(document => document.current_version?.status === 'ready')
);
const selectedDocuments = computed(() =>
  selectableDocuments.value.filter(document => checkedDocumentIds.value.includes(document.id))
);
const capabilityState = computed<'loading' | 'ready' | 'rule' | 'error'>(() => {
  if (props.optionsLoading) return 'loading';
  if (props.optionsError || !props.options) return 'error';
  return props.options.llm_available === false ? 'rule' : 'ready';
});
const capabilityText = computed(() => {
  if (capabilityState.value === 'loading') return '正在检测解析能力';
  if (capabilityState.value === 'rule') return '仅内置规则可用';
  return '大模型已就绪';
});
const modeOptions = computed(() => [
  {
    label:
      capabilityState.value === 'ready'
        ? '自动（规则线索 + 大模型）'
        : capabilityState.value === 'rule'
          ? '自动（仅内置规则）'
          : '自动（按检测结果）',
    value: 'auto' as const
  },
  { label: '只用内置规则', value: 'rule' as const },
  {
    label:
      capabilityState.value === 'error'
        ? '大模型（检测失败）'
        : props.options?.llm_available === false
          ? '大模型（当前未配置）'
          : capabilityState.value === 'loading'
            ? '大模型（检测中）'
            : '直接用大模型',
    value: 'ai' as const,
    disabled: capabilityState.value !== 'ready'
  }
]);

watch(visible, show => {
  if (!show) {
    clearTimeout(loadTimer);
    return;
  }
  checkedDocumentIds.value = [];
  projectId.value = null;
  defaultProjectId.value = props.defaultProjectId ?? null;
  mode.value = props.optionsError || props.options?.llm_available === false ? 'rule' : 'auto';
  void loadDocuments();
});

watch(
  () => [props.optionsError, props.options?.llm_available] as const,
  ([error, llmAvailable]) => {
    if (error || llmAvailable === false) mode.value = 'rule';
  }
);

watch([keyword, projectId], () => {
  if (!visible.value) return;
  clearTimeout(loadTimer);
  loadTimer = setTimeout(() => void loadDocuments(), 250);
});

onBeforeUnmount(() => clearTimeout(loadTimer));

async function loadDocuments() {
  const sequence = ++requestSequence;
  loading.value = true;
  try {
    const { data, error } = await fetchLibraryDocuments({
      keyword: keyword.value.trim() || undefined,
      project_id: projectId.value,
      page: 1,
      pageSize: 200
    });
    if (sequence !== requestSequence || error || !data) return;

    documents.value = data.items;
    total.value = data.total;
    checkedDocumentIds.value = checkedDocumentIds.value.filter(id =>
      data.items.some(document => document.id === id && document.current_version?.status === 'ready')
    );
  } finally {
    if (sequence === requestSequence) loading.value = false;
  }
}

function updateCheckedIds(keys: Array<string | number>) {
  checkedDocumentIds.value = keys as number[];
}

function categoryLabel(value: string) {
  return libraryCategoryLabel(value);
}

function documentRowKey(row: Api.Library.Document) {
  return row.id;
}

const columns: NaiveUI.TableColumn<Api.Library.Document>[] = [
  { type: 'selection', width: 40, fixed: 'left' },
  {
    title: '资料名称',
    key: 'title',
    minWidth: 220,
    align: 'left',
    titleAlign: 'center',
    render: row =>
      h('div', { class: 'min-w-0' }, [
        h('div', { class: 'truncate text-12px font-400 text-ink', title: row.title }, row.title),
        h('div', { class: 'mt-3px flex items-center gap-6px text-10px text-muted' }, [
          h('span', { class: 'truncate' }, row.project?.name ?? '未归类项目'),
          h('span', '·'),
          h('span', categoryLabel(row.category))
        ])
      ])
  },
  {
    title: '当前版本',
    key: 'current_version',
    width: 96,
    align: 'center',
    titleAlign: 'center',
    render: row =>
      h(
        NTag,
        {
          size: 'tiny',
          type: row.current_version ? 'info' : 'default',
          bordered: false,
          title: row.current_version?.original_filename ?? '还没有可用版本'
        },
        { default: () => `V${row.current_version?.version_no ?? '-'}` }
      )
  },
  {
    title: '导入状态',
    key: 'import_status',
    width: 90,
    align: 'center',
    titleAlign: 'center',
    render: row => {
      const meta = LIBRARY_IMPORT_STATUS_META[row.import_status] ?? LIBRARY_IMPORT_STATUS_META.unavailable;
      return h(
        NTag,
        { size: 'tiny', type: meta.type, bordered: false, title: meta.hint },
        {
          default: () => meta.label
        }
      );
    }
  }
];
const tableScrollX = columns.reduce((sum, column) => sum + Number(column.width ?? column.minWidth ?? 120), 0);

function requestCreate() {
  if (!selectedDocuments.value.length || submitting.value) {
    if (!selectedDocuments.value.length) window.$message?.warning('先选择要导入的资料');
    return;
  }

  const count = selectedDocuments.value.length;
  const reimportCount = selectedDocuments.value.filter(document => document.import_status === 'imported').length;
  window.$dialog?.warning({
    title: '创建导入任务',
    content: `将为 ${count} 份资料创建独立解析任务。解析在后台排队执行，单份失败不会影响其他资料。${
      reimportCount ? `其中 ${reimportCount} 份当前版本已导入过，继续会再次生成记录。` : ''
    }`,
    positiveText: '开始导入',
    negativeText: '取消',
    onPositiveClick: async () => {
      await submitImportTasks(
        selectedDocuments.value.map(document => document.current_version?.id).filter((id): id is number => Boolean(id))
      );
    }
  });
}

function handleImportReady(payload: { versionIds: number[]; titles: string[] }) {
  if (!payload.versionIds.length || submitting.value) return;

  window.$dialog?.warning({
    title: '资料处理完成',
    content: `已归档 ${payload.versionIds.length} 个可用于导入的新版本。现在创建解析任务？生成记录前仍需要逐条核对草稿。`,
    positiveText: '创建导入任务',
    negativeText: '稍后处理',
    onPositiveClick: async () => {
      const result = await submitImportTasks(payload.versionIds);
      if (result) uploadImportVisible.value = false;
    }
  });
}

async function submitImportTasks(versionIds: number[]) {
  if (!versionIds.length || submitting.value) return null;

  submitting.value = true;
  try {
    const { data, error } = await createLibraryImportTasks({
      version_ids: versionIds,
      mode: mode.value,
      project_id: defaultProjectId.value,
      assignee_id: assigneeId.value,
      create_worklogs: createWorklogs.value
    });
    if (error || !data) return null;

    if (data.errors.length) {
      window.$message?.warning(`已创建 ${data.tasks.length} 个任务；${data.errors.join('；')}`);
    } else {
      window.$message?.success(`已创建 ${data.tasks.length} 个导入任务`);
    }
    visible.value = false;
    emit('created', data);
    return data;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    class="import-create-dialog"
    title="批量导入资料"
    :style="{
      width: 'min(1040px, calc(100vw - 32px))',
      height: 'min(720px, calc(100vh - 32px))'
    }"
    block-scroll
  >
    <div class="flex h-full min-h-0 flex-col gap-10px">
      <NAlert type="info" size="small" :bordered="false">
        从资料库选择具体版本。每份资料会生成一条独立任务，解析草稿保存到任务记录，刷新页面后仍可继续核对。
      </NAlert>

      <section class="grid gap-x-10px gap-y-8px rd-10px border border-line bg-sunken px-12px py-9px lg:grid-cols-4">
        <div>
          <div class="mb-6px flex items-center justify-between gap-6px text-12px text-muted">
            <span>解析方式</span>
            <span
              class="text-10px"
              :class="
                capabilityState === 'error'
                  ? 'text-danger'
                  : capabilityState === 'rule'
                    ? 'text-warn'
                    : capabilityState === 'ready'
                      ? 'text-primary'
                      : 'text-muted'
              "
            >
              {{ capabilityText }}
            </span>
          </div>
          <NSelect
            v-model:value="mode"
            :options="modeOptions"
            :disabled="optionsLoading"
            aria-label="解析方式"
          />
        </div>
        <div>
          <span class="field-label">兜底项目</span>
          <NSelect
            v-model:value="defaultProjectId"
            :options="metaStore.projectOptions"
            clearable
            filterable
            placeholder="条目自带项目优先"
            aria-label="兜底项目"
          />
        </div>
        <div>
          <span class="field-label">兜底负责人</span>
          <NSelect
            v-model:value="assigneeId"
            :options="metaStore.userOptions"
            clearable
            filterable
            placeholder="不指定"
            aria-label="兜底负责人"
          />
        </div>
        <label class="flex min-h-34px cursor-pointer items-center gap-8px self-end text-12px text-ink">
          <NSwitch v-model:value="createWorklogs" size="small" />
          按人天同时记工时
        </label>
        <div v-if="capabilityState === 'error'" class="lg:col-span-4">
          <div
            class="flex flex-wrap items-center gap-8px rd-8px border border-danger/25 bg-danger-soft px-10px py-7px text-11px text-danger"
          >
            <SvgIcon icon="mdi:alert-circle-outline" class="text-14px" />
            <span>能力检测失败，已切换为仅内置规则。设置只影响新任务。</span>
            <NButton size="tiny" secondary :loading="optionsLoading" @click="emit('retryOptions')">重新检测</NButton>
          </div>
        </div>
      </section>

      <div class="flex flex-wrap items-center gap-8px">
        <div class="w-280px shrink-0 max-sm:w-full">
          <NInput
            v-model:value="keyword"
            clearable
            size="small"
            placeholder="搜索资料名称"
            aria-label="搜索资料名称"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <NSelect
          v-model:value="projectId"
          clearable
          filterable
          size="small"
          class="w-180px max-sm:w-full"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
          aria-label="筛选项目"
        />
        <span class="text-11px text-muted">
          可选 {{ selectableDocuments.length }} 份
          <template v-if="total > documents.length">· 共 {{ total }} 份，请用关键词缩小范围</template>
        </span>
        <div class="ml-auto flex flex-wrap items-center gap-8px">
          <span v-if="selectedDocuments.length" class="text-11px text-primary">
            已选 {{ selectedDocuments.length }} 份
          </span>
          <NButton size="small" secondary @click="uploadImportVisible = true">
            <template #icon><SvgIcon icon="mdi:cloud-upload-outline" /></template>
            上传并导入
          </NButton>
        </div>
      </div>

      <div class="min-h-0 flex-1 overflow-hidden rd-9px border border-line">
        <NDataTable
          flex-height
          class="h-full"
          size="small"
          :bordered="false"
          :single-line="false"
          :loading="loading"
          :data="selectableDocuments"
          :columns="columns"
          :checked-row-keys="checkedDocumentIds"
          :row-key="documentRowKey"
          :pagination="false"
          :scroll-x="tableScrollX"
          @update:checked-row-keys="updateCheckedIds"
        >
          <template #empty>
            <div class="flex flex-col items-center gap-6px px-20px py-28px text-center">
              <SvgIcon icon="mdi:bookshelf" class="text-24px text-muted" />
              <p class="m-0 text-12px font-500 text-ink">没有可导入的资料版本</p>
              <span class="text-11px text-muted">可以先上传新资料，处理完成后会自动回到这里创建导入任务。</span>
              <NButton size="small" type="primary" class="mt-3px" @click="uploadImportVisible = true">
                上传并导入
              </NButton>
            </div>
          </template>
        </NDataTable>
      </div>
    </div>

    <template #footer>
      <div class="flex flex-wrap items-center justify-end gap-8px">
        <span class="mr-auto text-11px text-muted">只列出已处理完成、可以解析的当前版本。</span>
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" :disabled="!selectedDocuments.length" @click="requestCreate">
          <template #icon><SvgIcon icon="mdi:file-import-outline" /></template>
          导入 {{ selectedDocuments.length || '' }} 份资料
        </NButton>
      </div>
    </template>
  </NModal>

  <LibraryUploadDialog
    v-model:visible="uploadImportVisible"
    :default-project-id="defaultProjectId"
    import-after-processing
    @import-ready="handleImportReady"
  />
</template>

<style scoped>
:global(.import-create-dialog .n-card-content) {
  flex: 1 1 auto;
  min-height: 0;
  overflow: hidden;
}
</style>
