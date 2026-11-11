<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import type { TagProps, UploadFileInfo, UploadInst } from 'naive-ui';
import {
  fetchLibraryUploads,
  resolveLibraryUpload,
  uploadLibraryFile,
  uploadLibraryVersion
} from '@/service/api';
import { LIBRARY_CATEGORY_OPTIONS, formatFileSize } from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';

defineOptions({ name: 'LibraryUploadDialog' });

const props = withDefaults(
  defineProps<{
    targetDocumentId?: number | null;
    defaultProjectId?: number | null;
    defaultCategory?: string;
    importAfterProcessing?: boolean;
  }>(),
  {
    targetDocumentId: null,
    defaultProjectId: null,
    defaultCategory: 'other',
    importAfterProcessing: false
  }
);

const emit = defineEmits<{
  uploaded: [];
  importReady: [payload: { versionIds: number[]; titles: string[] }];
}>();
const visible = defineModel<boolean>('visible', { required: true });

type LocalStatus = 'ready' | 'uploading' | 'processing' | 'needs_confirmation' | 'duplicate' | 'resolved' | 'failed';

interface UploadRow {
  key: string;
  file: File;
  draftId?: number;
  status: LocalStatus;
  message?: string;
  title: string;
  candidateId?: number | null;
  candidateTitle?: string | null;
  matchScore?: number | null;
  resolvedDocumentId?: number | null;
  resolvedVersionId?: number | null;
}

const uploadRef = ref<UploadInst | null>(null);
const metaStore = useMetaStore();
const fileList = ref<UploadFileInfo[]>([]);
const rows = ref<UploadRow[]>([]);
const busy = reactive<Record<number, boolean>>({});
const batchId = ref('');
const polling = ref(false);
const projectId = ref<number | null>(props.defaultProjectId);
const category = ref(props.defaultCategory);
const versionNote = ref('');
let pollTimer: ReturnType<typeof setTimeout> | undefined;
let lastImportReadyKey = '';

const isVersionUpload = computed(() => Boolean(props.targetDocumentId));
const accepted = '.doc,.docx,.xls,.xlsx,.txt,.md,.markdown,.pdf';
const processingCount = computed(() => rows.value.filter(row => ['uploading', 'processing'].includes(row.status)).length);
const resolvedCount = computed(() => rows.value.filter(row => row.status === 'resolved').length);
const pendingCount = computed(
  () => rows.value.filter(row => ['needs_confirmation', 'duplicate'].includes(row.status)).length
);
const pendingUploadCount = computed(
  () => rows.value.filter(row => row.status === 'ready' || row.status === 'failed').length
);

watch(visible, open => {
  if (!open) return;

  reset();
  projectId.value = props.defaultProjectId ?? null;
  category.value = props.defaultCategory;
});

const maxUploadFiles = computed(() => (isVersionUpload.value ? 1 : 20));
const uploadLimitReached = computed(() => rows.value.length >= maxUploadFiles.value);
const addMoreDisabled = computed(
  () => (uploadLimitReached.value && !isVersionUpload.value) || polling.value || processingCount.value > 0
);
const remainingUploadText = computed(() => {
  if (isVersionUpload.value) return '仅支持 1 个';
  if (uploadLimitReached.value) return '已达上限';
  return `还可添加 ${maxUploadFiles.value - rows.value.length} 个`;
});

function fileKey(file: File) {
  return `${file.name}:${file.size}:${file.lastModified}`;
}

function createUploadRow(file: File): UploadRow {
  return {
    key: fileKey(file),
    file,
    status: 'ready',
    title: file.name.replace(/\.[^.]+$/, '')
  };
}

function reset() {
  clearTimeout(pollTimer);
  fileList.value = [];
  rows.value = [];
  batchId.value = '';
  versionNote.value = '';
  polling.value = false;
  lastImportReadyKey = '';
  Object.keys(busy).forEach(key => {
    busy[Number(key)] = false;
  });
}

function newBatchId() {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) return crypto.randomUUID().replaceAll('-', '');
  return `${Date.now()}${Math.random().toString(16).slice(2)}`;
}

function handleChange({ fileList: next }: { fileList: UploadFileInfo[] }) {
  const selected = next.slice(-maxUploadFiles.value);
  fileList.value = selected;

  const files = selected.map(item => item.file).filter((file): file is File => Boolean(file));
  if (isVersionUpload.value) {
    const file = files.at(-1);
    rows.value = file ? [rows.value.find(row => row.key === fileKey(file)) ?? createUploadRow(file)] : [];
    return;
  }

  const knownKeys = new Set(rows.value.map(row => row.key));
  const additions = files.filter(file => !knownKeys.has(fileKey(file))).map(createUploadRow);
  if (additions.length) {
    rows.value = [...rows.value, ...additions].slice(0, maxUploadFiles.value);
  }
}

function statusLabel(status: LocalStatus) {
  return {
    ready: '待上传',
    uploading: '上传中',
    processing: '转换与识别中',
    needs_confirmation: '待确认版本',
    duplicate: '重复文件',
    resolved: '已归档',
    failed: '处理失败'
  }[status];
}

function statusType(status: LocalStatus): TagProps['type'] {
  if (status === 'resolved') return 'success';
  if (status === 'failed') return 'error';
  if (status === 'needs_confirmation' || status === 'duplicate') return 'warning';
  return 'info';
}

function statusIconClass(status: LocalStatus) {
  if (status === 'resolved') return 'bg-success/10 text-success';
  if (status === 'failed') return 'bg-error/10 text-error';
  if (status === 'needs_confirmation' || status === 'duplicate') return 'bg-warn-soft text-warn';
  return 'bg-primary-soft text-primary';
}

async function startUpload() {
  if (!rows.value.length || processingCount.value) return;

  batchId.value = newBatchId();
  const pendingRows = rows.value.filter(row => row.status === 'ready' || row.status === 'failed');
  for (const row of pendingRows) {
    row.status = 'uploading';
    row.message = '';
    try {
      const { data, error } = isVersionUpload.value
        ? await uploadLibraryVersion(props.targetDocumentId as number, {
            file: row.file,
            batchId: batchId.value,
            versionNote: versionNote.value.trim() || undefined
          })
        : await uploadLibraryFile({
            file: row.file,
            projectId: projectId.value,
            category: category.value,
            batchId: batchId.value,
            versionNote: versionNote.value.trim() || undefined
          });

      if (error || !data) {
        row.status = 'failed';
        row.message = '上传失败，可单独重试';
        continue;
      }

      row.draftId = data.draft.id;
      row.status = 'processing';
    } catch {
      row.status = 'failed';
      row.message = '上传中断，可单独重试';
    }
  }

  fileList.value = [];
  await pollUploads();
}

async function pollUploads() {
  if (!batchId.value) return;

  polling.value = true;
  let attempts = 0;
  try {
    while (visible.value || processingCount.value) {
      const { data, error } = await fetchLibraryUploads(batchId.value);
      if (error || !data) break;

      let stillProcessing = false;
      for (const row of rows.value) {
        if (!row.draftId) continue;
        const draft = data.find(item => item.id === row.draftId);
        if (!draft) continue;

        row.status = draft.status;
        row.message = draft.error ?? draft.display_status;
        row.title = draft.title;
        row.candidateId = draft.candidate_document_id ?? null;
        row.candidateTitle = draft.candidate_document?.title ?? null;
        row.matchScore = draft.match_score ?? null;
        row.resolvedDocumentId = draft.resolved_document_id ?? null;
        row.resolvedVersionId = draft.resolved_version_id ?? null;
        if (draft.status === 'processing') stillProcessing = true;
      }

      if (!stillProcessing) {
        emit('uploaded');
        notifyReadyForImport();
        break;
      }
      if (++attempts >= 120) {
        window.$message?.warning('资料仍在后台处理，可关闭窗口稍后回来查看');
        break;
      }
      await new Promise<void>(resolve => {
        pollTimer = setTimeout(resolve, 1500);
      });
    }
  } finally {
    polling.value = false;
  }
}

async function resolveRow(row: UploadRow, action: 'merge' | 'new_document' | 'ignore') {
  if (!row.draftId || busy[row.draftId]) return;

  busy[row.draftId] = true;
  try {
    const { data, error } = await resolveLibraryUpload(row.draftId, {
      action,
      document_id: action === 'merge' ? row.candidateId : undefined,
      title: action === 'new_document' ? row.title.trim() : undefined
    });
    if (error) return;

    row.status = action === 'ignore' ? 'resolved' : 'resolved';
    row.resolvedDocumentId = data?.id ?? null;
    row.resolvedVersionId = data?.current_version?.id ?? null;
    row.message =
      action === 'merge'
        ? `已归入「${row.candidateTitle ?? '资料'}」的新版本`
        : action === 'new_document'
          ? '已创建独立资料'
          : '已忽略这份上传';
    window.$message?.success(row.message);
    emit('uploaded');
    notifyReadyForImport();
  } finally {
    busy[row.draftId] = false;
  }
}

function notifyReadyForImport() {
  if (!props.importAfterProcessing || processingCount.value || pendingCount.value) return;

  const resolvedRows = rows.value.filter(row => row.resolvedVersionId);
  const versionIds = [...new Set(resolvedRows.map(row => row.resolvedVersionId as number))];
  if (!versionIds.length) return;

  const key = versionIds.sort((left, right) => left - right).join(',');
  if (key === lastImportReadyKey) return;
  lastImportReadyKey = key;
  emit('importReady', {
    versionIds,
    titles: resolvedRows.map(row => row.title)
  });
}

function retry(row: UploadRow) {
  row.status = 'ready';
  row.message = '';
}

function close() {
  if (processingCount.value) {
    window.$dialog?.warning({
      title: '处理中，确认关闭？',
      content: '文件已经进入后台队列，关闭后仍会继续处理。可以稍后回到资料库查看结果。',
      positiveText: '关闭',
      negativeText: '继续等待',
      onPositiveClick: () => {
        visible.value = false;
      }
    });
    return;
  }
  visible.value = false;
}

onBeforeUnmount(() => clearTimeout(pollTimer));
onMounted(() => {
  void metaStore.load();
});
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    :title="
      isVersionUpload
        ? '上传资料新版本'
        : importAfterProcessing
          ? '上传并导入'
          : '上传到资料库'
    "
    :style="{ width: 'min(760px, calc(100vw - 32px))', maxHeight: 'calc(100vh - 32px)' }"
    content-scrollable
    @close="close"
  >
    <div class="flex flex-col gap-10px">
      <section v-if="!isVersionUpload" class="grid gap-8px sm:grid-cols-2">
        <NFormItem label="所属项目" :show-feedback="false">
          <NSelect
            v-model:value="projectId"
            clearable
            filterable
            placeholder="不选则归入当前部门"
            :options="metaStore.projectOptions"
            :disabled="Boolean(rows.length)"
          />
        </NFormItem>
        <NFormItem label="资料类型" :show-feedback="false">
          <NSelect
            v-model:value="category"
            :options="LIBRARY_CATEGORY_OPTIONS"
            :disabled="Boolean(rows.length)"
          />
        </NFormItem>
      </section>

      <NFormItem v-if="isVersionUpload" label="版本说明" :show-feedback="false">
        <NInput v-model:value="versionNote" maxlength="2000" placeholder="例如：补充验收范围，或说明本次修改" />
      </NFormItem>

      <NUpload
        v-show="!rows.length"
        ref="uploadRef"
        v-model:file-list="fileList"
        :multiple="!isVersionUpload"
        :max="isVersionUpload ? 1 : 20"
        :default-upload="false"
        :show-file-list="false"
        :accept="accepted"
        :disabled="polling || processingCount > 0"
        @change="handleChange"
      >
        <NUploadDragger class="transition-colors hover:border-primary">
          <div class="flex flex-col items-center gap-8px px-20px py-24px text-center">
            <span class="grid h-48px w-48px place-items-center rd-15px bg-primary-soft text-25px text-primary">
              <SvgIcon icon="mdi:file-multiple-outline" />
            </span>
            <p class="m-0 text-14px font-600 text-ink">
              <template v-if="isVersionUpload">选择这一版文件</template>
              <template v-else-if="importAfterProcessing">选择要上传并导入的文件</template>
              <template v-else>选择要归档到资料库的文件</template>
            </p>
            <p class="m-0 max-w-460px text-12px leading-relaxed text-muted">
              支持 DOC、DOCX、XLS、XLSX、TXT、Markdown、PDF。系统会自动识别完全重复文件和疑似历史版本。
            </p>
          </div>
        </NUploadDragger>
      </NUpload>

      <section v-if="rows.length" class="overflow-hidden rd-10px border border-line">
        <header
          class="flex flex-wrap items-center gap-x-10px gap-y-3px border-b border-line bg-sunken px-12px py-6px text-11px text-muted"
        >
          <strong class="text-12px font-600 text-ink">{{ rows.length }} 个文件</strong>
          <span>已归档 <b class="font-600 text-success">{{ resolvedCount }}</b></span>
          <span v-if="pendingCount">待确认 <b class="font-600 text-warn">{{ pendingCount }}</b></span>
          <div class="ml-auto flex items-center gap-10px">
            <span v-if="processingCount" class="inline-flex items-center gap-5px text-primary">
              <NSpin :size="12" />
              后台处理中
            </span>
            <span class="text-10px text-muted">{{ remainingUploadText }}</span>
            <button
              type="button"
              class="inline-flex cursor-pointer items-center gap-2px border-0 bg-transparent p-0 text-11px text-primary transition-colors hover:text-primary-hover disabled:cursor-not-allowed disabled:text-muted"
              :disabled="addMoreDisabled"
              @click="uploadRef?.openOpenFileDialog()"
            >
              <SvgIcon icon="mdi:plus" class="text-13px" />
              {{ isVersionUpload ? '重新选择' : '继续添加' }}
            </button>
          </div>
        </header>

        <div class="max-h-[min(340px,34vh)] divide-y divide-line overflow-y-auto">
          <article v-for="row in rows" :key="row.key" class="px-12px py-7px">
            <div class="flex items-start gap-8px">
              <span
                class="mt-1px grid h-28px w-28px shrink-0 place-items-center rd-7px text-15px"
                :class="statusIconClass(row.status)"
              >
                <SvgIcon icon="mdi:file-document-outline" />
              </span>
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-x-7px gap-y-3px">
                  <strong class="min-w-0 truncate text-12px font-550 text-ink" :title="row.file.name">
                    {{ row.file.name }}
                  </strong>
                  <NTag size="tiny" :type="statusType(row.status)" :bordered="false">
                    {{ statusLabel(row.status) }}
                  </NTag>
                  <span class="text-10px tabular-nums text-muted">{{ formatFileSize(row.file.size) }}</span>
                </div>
                <p
                  v-if="row.message && row.message !== statusLabel(row.status)"
                  class="mt-3px mb-0 text-11px leading-relaxed text-muted"
                >
                  {{ row.message }}
                </p>
                <p v-if="row.candidateTitle" class="mt-4px mb-0 text-11px leading-relaxed text-warn">
                  疑似已有资料「{{ row.candidateTitle }}」
                  <span v-if="row.matchScore">，相似度 {{ Math.round(row.matchScore * 100) }}%</span>
                </p>
              </div>
              <NButton
                v-if="row.status === 'failed'"
                size="tiny"
                quaternary
                @click="retry(row)"
              >
                重试
              </NButton>
            </div>

            <div
              v-if="row.status === 'needs_confirmation' || row.status === 'duplicate'"
              class="mt-7px flex flex-wrap items-center gap-8px pl-36px"
            >
              <NInput v-model:value="row.title" size="tiny" class="w-220px max-sm:w-full" placeholder="资料标题" />
              <NButton
                v-if="row.status === 'needs_confirmation'"
                size="tiny"
                type="primary"
                :loading="busy[row.draftId ?? 0]"
                @click="resolveRow(row, 'merge')"
              >
                归入已有资料
              </NButton>
              <NButton size="tiny" :loading="busy[row.draftId ?? 0]" @click="resolveRow(row, 'new_document')">
                作为新资料
              </NButton>
              <NButton size="tiny" quaternary :loading="busy[row.draftId ?? 0]" @click="resolveRow(row, 'ignore')">
                忽略
              </NButton>
            </div>
          </article>
        </div>
      </section>

      <NAlert v-if="!isVersionUpload" type="info" size="small" :bordered="false">
        {{
          importAfterProcessing
            ? '文件先进入资料库处理队列；转换、OCR、索引和版本识别完成后自动创建导入任务，草稿仍需人工核对后才会生成台账。'
            : '上传只会归档到资料库并生成转换、OCR、索引和版本记录，不会直接生成台账；需要生成记录请到导入任务。'
        }}
      </NAlert>
    </div>

    <template #footer>
      <div class="flex flex-wrap items-center justify-end gap-8px">
        <span v-if="rows.length" class="mr-auto text-11px text-muted">
          {{
            isVersionUpload
              ? '新版文件会进入后台转换与版本识别队列。'
              : importAfterProcessing
                ? '疑似版本需要先确认，处理完成后才会创建导入任务。'
                : '可在列表里逐份确认疑似版本，关闭窗口不会中断后台处理。'
          }}
        </span>
        <NButton :disabled="polling" @click="close">关闭</NButton>
        <NButton
          type="primary"
          :disabled="!rows.length || polling || processingCount > 0"
          :loading="polling"
          @click="startUpload"
        >
          <template #icon><SvgIcon icon="mdi:cloud-upload-outline" /></template>
          {{
            importAfterProcessing ? '上传并创建导入任务' : '开始上传'
          }}
          <template v-if="pendingUploadCount"> · {{ pendingUploadCount }} 个文件</template>
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped>
:deep(.n-upload-trigger) {
  width: 100%;
}
</style>
