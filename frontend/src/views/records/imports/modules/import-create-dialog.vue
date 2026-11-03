<script setup lang="ts">
import { computed, h, ref, watch } from 'vue';
import { NButton, NTag } from 'naive-ui';
import { createImportTasks, fetchLibraryDocuments } from '@/service/api';
import { libraryCategoryLabel } from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';

defineOptions({ name: 'ImportCreateDialog' });

const props = defineProps<{
  options: Api.Document.Options | null;
  optionsLoading: boolean;
  defaultProjectId?: number | null;
}>();

const emit = defineEmits<{
  created: [result: Api.ImportTask.BatchCreateResult];
}>();

const visible = defineModel<boolean>('visible', { required: true });
const metaStore = useMetaStore();

const keyword = ref('');
const projectId = ref<number | null>(null);
const documents = ref<Api.Library.Document[]>([]);
const total = ref(0);
const loading = ref(false);
const submitting = ref(false);
const checkedDocumentIds = ref<number[]>([]);
const mode = ref<Api.Document.Mode>('auto');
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
const modeOptions = computed(() => [
  {
    label: props.options?.llm_available === false ? '自动（仅内置规则）' : '自动（规则线索 + 大模型）',
    value: 'auto' as const
  },
  { label: '只用内置规则', value: 'rule' as const },
  {
    label: props.options?.llm_available === false ? '大模型（当前未配置）' : '直接用大模型',
    value: 'ai' as const,
    disabled: props.options?.llm_available === false
  }
]);
const llmLabel = computed(() => {
  if (props.optionsLoading) return '正在检测解析能力';
  return props.options?.llm_available === false ? '仅规则可用' : '大模型已就绪';
});

watch(visible, show => {
  if (!show) {
    clearTimeout(loadTimer);
    return;
  }
  checkedDocumentIds.value = [];
  projectId.value = null;
  defaultProjectId.value = props.defaultProjectId ?? null;
  mode.value = props.options?.llm_available === false ? 'rule' : 'auto';
  void loadDocuments();
});

watch([keyword, projectId], () => {
  if (!visible.value) return;
  clearTimeout(loadTimer);
  loadTimer = setTimeout(() => void loadDocuments(), 250);
});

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
  { type: 'selection', width: 44, fixed: 'left' },
  {
    title: '资料名称',
    key: 'title',
    minWidth: 220,
    render: row =>
      h('div', { class: 'min-w-0' }, [
        h('div', { class: 'truncate text-13px font-550 text-ink', title: row.title }, row.title),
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
    width: 190,
    align: 'center',
    titleAlign: 'center',
    render: row =>
      h('div', { class: 'flex min-w-0 flex-col items-center gap-3px' }, [
        h(
          NTag,
          { size: 'tiny', type: 'info', bordered: false },
          { default: () => `V${row.current_version?.version_no ?? '-'}` }
        ),
        h(
          'span',
          {
            class: 'block max-w-176px truncate text-10px text-muted',
            title: row.current_version?.original_filename
          },
          row.current_version?.original_filename ?? '还没有可用版本'
        )
      ])
  }
];

function requestCreate() {
  if (!selectedDocuments.value.length || submitting.value) {
    if (!selectedDocuments.value.length) window.$message?.warning('先选择要导入的资料');
    return;
  }

  const count = selectedDocuments.value.length;
  window.$dialog?.warning({
    title: '创建导入任务',
    content: `将为 ${count} 份资料创建独立解析任务。解析在后台排队执行，单份失败不会影响其他资料。`,
    positiveText: '开始导入',
    negativeText: '取消',
    onPositiveClick: async () => {
      submitting.value = true;
      try {
        const { data, error } = await createImportTasks({
          version_ids: selectedDocuments.value
            .map(document => document.current_version?.id)
            .filter((id): id is number => Boolean(id)),
          mode: mode.value,
          project_id: defaultProjectId.value,
          assignee_id: assigneeId.value,
          create_worklogs: createWorklogs.value
        });
        if (error || !data) return;

        if (data.errors.length) {
          window.$message?.warning(`已创建 ${data.tasks.length} 个任务；${data.errors.join('；')}`);
        } else {
          window.$message?.success(`已创建 ${data.tasks.length} 个导入任务`);
        }
        visible.value = false;
        emit('created', data);
      } finally {
        submitting.value = false;
      }
    }
  });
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
      height: 'min(760px, calc(100vh - 32px))'
    }"
    block-scroll
  >
    <div class="flex h-full min-h-0 flex-col gap-14px">
      <NAlert type="info" :bordered="false">
        从资料库选择具体版本。每份资料会生成一条独立任务，解析草稿保存到任务记录，刷新页面后仍可继续核对。
      </NAlert>

      <section class="grid gap-10px rd-10px border border-line bg-sunken px-14px py-12px lg:grid-cols-4">
        <div>
          <span class="field-label">解析方式</span>
          <NSelect v-model:value="mode" :options="modeOptions" :disabled="optionsLoading" />
        </div>
        <div>
          <span class="field-label">兜底项目</span>
          <NSelect
            v-model:value="defaultProjectId"
            :options="metaStore.projectOptions"
            clearable
            filterable
            placeholder="条目自带项目优先"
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
          />
        </div>
        <label class="flex min-h-34px cursor-pointer items-center gap-8px self-end text-12px text-ink">
          <NSwitch v-model:value="createWorklogs" size="small" />
          按人天同时记工时
        </label>
        <p class="m-0 text-10px text-muted lg:col-span-4">
          {{ llmLabel }}。设置只影响新任务，草稿生成后仍可逐条调整。
        </p>
      </section>

      <div class="flex flex-wrap items-center gap-8px">
        <div class="w-280px shrink-0 max-sm:w-full">
          <NInput v-model:value="keyword" clearable size="small" placeholder="搜索资料名称">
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
        />
        <span class="text-11px text-muted">
          可选 {{ selectableDocuments.length }} 份
          <template v-if="total > documents.length"> · 共 {{ total }} 份，请用关键词缩小范围</template>
        </span>
        <span v-if="selectedDocuments.length" class="ml-auto text-11px text-primary">
          已选 {{ selectedDocuments.length }} 份
        </span>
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
          @update:checked-row-keys="updateCheckedIds"
        >
          <template #empty>
            <div class="flex flex-col items-center gap-6px px-20px py-40px text-center">
              <SvgIcon icon="mdi:bookshelf" class="text-28px text-muted" />
              <p class="m-0 text-13px font-550 text-ink">没有可导入的资料版本</p>
              <span class="text-11px text-muted">先到资料库上传资料，等版本处理完成后再回来导入。</span>
            </div>
          </template>
        </NDataTable>
      </div>
    </div>

    <template #footer>
      <div class="flex flex-wrap items-center justify-end gap-8px">
        <span class="mr-auto text-11px text-muted">只列出已处理完成、可以解析的当前版本。</span>
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton
          type="primary"
          :loading="submitting"
          :disabled="!selectedDocuments.length"
          @click="requestCreate"
        >
          <template #icon><SvgIcon icon="mdi:file-import-outline" /></template>
          导入 {{ selectedDocuments.length || '' }} 份资料
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped>
:global(.import-create-dialog .n-card-content) {
  flex: 1 1 auto;
  min-height: 0;
  overflow: hidden;
}
</style>
