<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import {
  commitDocument,
  commitLibraryImport,
  fetchDocumentOptions,
  parseLibraryImport
} from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import DocumentOptions from './modules/document-options.vue';
import DocumentPreview from './modules/document-preview.vue';
import DocumentUpload from './modules/document-upload.vue';
import type { EditableDocumentEntry, EditableDocumentEntryPatch } from './modules/types';

/**
 * 文档导入：上传 Word / Markdown / Excel → 解析成记录草稿 → 人工确认 → 生成记录。
 *
 * 解析是混合的：规则提取日期、人天、来源和图片位置，大模型按语义拆条并合并线索。
 * 预览这一步不能省，入库前必须有人过一眼。
 */
const router = useRouter();
const route = useRoute();
const metaStore = useMetaStore();

const options = ref<Api.Document.Options | null>(null);
const optionsLoading = ref(true);
const mode = ref<Api.Document.Mode>('auto');
const result = ref<Api.Document.ParseResult | null>(null);
const entries = ref<EditableDocumentEntry[]>([]);
const checkedKeys = ref<number[]>([]);
const submitting = ref(false);
const libraryLoading = ref(false);
const defaultProjectId = ref<number | null>(null);
const defaultAssigneeId = ref<number | null>(null);
const createWorklogs = ref(true);
const libraryDocumentId = computed(() => {
  const value = route.query.library_document_id;
  return typeof value === 'string' && Number(value) > 0 ? Number(value) : null;
});
const libraryVersionId = computed(() => {
  const value = route.query.version_id;
  return typeof value === 'string' && Number(value) > 0 ? Number(value) : null;
});
const importingFromLibrary = computed(() => Boolean(libraryDocumentId.value));

const llmAvailable = computed<boolean | null>(
  () => result.value?.llm_available ?? options.value?.llm_available ?? null
);
const checkedEntries = computed(() => entries.value.filter(entry => checkedKeys.value.includes(entry.key)));
const warningCount = computed(() => entries.value.filter(entry => entry.warning).length);
const selectedWarningCount = computed(() => checkedEntries.value.filter(entry => entry.warning).length);
const selectedImageCount = computed(() =>
  checkedEntries.value.reduce((total, entry) => total + entry.images.length, 0)
);
const worklogPreview = computed(
  () => checkedEntries.value.filter(entry => entry.work_days && entry.work_days > 0).length
);
const steps = computed(() => [
  { label: '上传文档', active: !result.value, done: Boolean(result.value) },
  { label: '核对草稿', active: Boolean(result.value), done: false },
  { label: '生成记录', active: false, done: false }
]);

function handleParsed(parsed: Api.Document.ParseResult) {
  result.value = parsed;
  if (options.value) options.value.llm_available = parsed.llm_available;
  entries.value = parsed.entries.map((entry, index) => ({
    ...entry,
    key: index,
    work_days: entry.days ?? null
  }));
  checkedKeys.value = entries.value.map(entry => entry.key);
}

async function save() {
  if (!checkedEntries.value.length) return;

  submitting.value = true;
  try {
    const payload = {
      import_id: result.value?.import_id,
      project_id: defaultProjectId.value,
      assignee_id: defaultAssigneeId.value,
      create_worklogs: createWorklogs.value,
      entries: checkedEntries.value.map(entry => ({
        title: entry.title.trim(),
        type: entry.type,
        description: entry.description,
        source: entry.source,
        raw_text: entry.raw_text,
        status: entry.status,
        priority: entry.priority,
        due_date: entry.due_date,
        estimated_days: entry.estimated_days,
        occurred_on: entry.occurred_on,
        completed_on: entry.completed_on,
        // 后端的 work_days 必须大于 0，输入框清成 0 时按“不报工”处理
        work_days: createWorklogs.value && entry.work_days && entry.work_days > 0 ? entry.work_days : null,
        work_date: entry.occurred_on,
        image_keys: entry.images.map(image => image.key)
      }))
    };
    const response =
      importingFromLibrary.value && libraryDocumentId.value
        ? await commitLibraryImport(libraryDocumentId.value, {
            ...payload,
            version_id: libraryVersionId.value,
            relation_type: 'source'
          })
        : await commitDocument(payload);
    const { data, error } = response;

    if (error || !data) return;

    window.$message?.success(
      `已生成 ${data.created} 条记录${data.attachments ? `，附带 ${data.attachments} 张图片` : ''}${data.worklogs ? `，同时报了 ${data.worklogs} 笔工时` : ''}${importingFromLibrary.value ? '，已固定关联来源资料版本' : ''}`
    );
    router.push({ name: 'records_ledger' });
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!checkedEntries.value.length) {
    window.$message?.warning('先勾选要入库的条目');
    return;
  }

  const emptyTitle = checkedEntries.value.find(entry => !entry.title.trim());

  if (emptyTitle) {
    window.$message?.warning(`第 ${emptyTitle.key + 1} 条的标题为空，请补全后再生成`);
    return;
  }

  const worklogText = createWorklogs.value && worklogPreview.value ? `，并写入 ${worklogPreview.value} 笔工时` : '';
  const imageText = selectedImageCount.value ? `，并写入 ${selectedImageCount.value} 张图片附件` : '';
  const warningText = selectedWarningCount.value
    ? `\n其中 ${selectedWarningCount.value} 条带有解析提示，请确认已经逐条核对。`
    : '';

  window.$dialog?.warning({
    title: '确认生成记录',
    content: `文件：${result.value?.filename ?? '—'}\n将生成 ${checkedEntries.value.length} 条记录${imageText}${worklogText}。${warningText}\n\n生成后仍可在记录台账里继续调整。`,
    contentStyle: { whiteSpace: 'pre-line' },
    positiveText: '确认生成',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}

function reset() {
  if (importingFromLibrary.value && libraryDocumentId.value) {
    router.push({ name: 'library', params: { id: libraryDocumentId.value } });
    return;
  }

  result.value = null;
  entries.value = [];
  checkedKeys.value = [];
}

function patchEntry(key: number, patch: EditableDocumentEntryPatch) {
  const entry = entries.value.find(item => item.key === key);

  if (entry) Object.assign(entry, patch);
}

async function loadLibraryImport() {
  if (!libraryDocumentId.value) return;

  libraryLoading.value = true;
  try {
    const { data, error } = await parseLibraryImport(
      libraryDocumentId.value,
      libraryVersionId.value,
      mode.value
    );
    if (error || !data) return;

    handleParsed(data.parse);
  } finally {
    libraryLoading.value = false;
  }
}

onMounted(async () => {
  const [, optionsRes] = await Promise.all([metaStore.load(), fetchDocumentOptions()]);

  options.value = optionsRes.data;
  optionsLoading.value = false;

  if (mode.value === 'ai' && options.value?.llm_available === false) {
    mode.value = 'auto';
  }
  if (importingFromLibrary.value) {
    await loadLibraryImport();
  }
});
</script>

<template>
  <div class="flex flex-col">
    <PageHeader>
      <template #left>
        <ol class="m-0 flex list-none flex-wrap items-center gap-6px p-0">
          <li v-for="(step, index) in steps" :key="step.label" class="flex items-center gap-6px">
            <span
              class="grid h-20px w-20px place-items-center rd-full text-11px font-600"
              :class="
                step.done
                  ? 'bg-primary text-white'
                  : step.active
                    ? 'bg-primary-soft text-primary ring-1 ring-primary/30'
                    : 'bg-sunken text-muted'
              "
            >
              <SvgIcon v-if="step.done" icon="mdi:check" class="text-12px" />
              <template v-else>{{ index + 1 }}</template>
            </span>
            <span :class="step.active || step.done ? 'text-12px font-500 text-ink' : 'text-12px text-muted'">
              {{ step.label }}
            </span>
            <span v-if="index < steps.length - 1" class="mx-2px h-1px w-18px bg-line" />
          </li>
        </ol>
      </template>
      <template #actions>
        <NButton
          quaternary
          @click="
            importingFromLibrary && libraryDocumentId
              ? router.push({ name: 'library', params: { id: libraryDocumentId } })
              : router.push({ name: 'records_ledger' })
          "
        >
          <template #icon><SvgIcon icon="mdi:arrow-left" /></template>
          {{ importingFromLibrary ? '返回资料详情' : '返回台账' }}
        </NButton>
      </template>
    </PageHeader>

    <NAlert v-if="importingFromLibrary" class="mb-12px" type="info" :bordered="false">
      正在从资料库读取解析草稿。确认生成后，记录会固定关联到这份资料的具体版本，后续资料上传新版本不会改变已有记录的依据。
    </NAlert>

    <div v-if="libraryLoading" class="card grid min-h-260px place-items-center">
      <div class="flex flex-col items-center gap-10px text-center">
        <NSpin size="small" />
        <p class="m-0 text-13px font-550 text-ink">正在读取资料并解析记录草稿</p>
        <span class="text-11px text-muted">PDF、Word 和 Excel 可能需要进行转换或 OCR。</span>
      </div>
    </div>

    <div v-else-if="!result" class="grid gap-16px lg:grid-cols-[260px_minmax(0,1fr)] lg:items-start">
      <DocumentOptions
        v-model:mode="mode"
        v-model:project-id="defaultProjectId"
        v-model:assignee-id="defaultAssigneeId"
        v-model:create-worklogs="createWorklogs"
        phase="parse"
        :llm-available="llmAvailable"
        :options-loading="optionsLoading"
        class="max-lg:order-2"
      />

      <DocumentUpload
        :mode="mode"
        :project-id="defaultProjectId"
        :max-upload-mb="options?.max_upload_mb ?? null"
        :supported-extensions="options?.supported_extensions ?? []"
        :legacy-extensions="options?.legacy_extensions ?? {}"
        class="max-lg:order-1"
        @parsed="handleParsed"
      />
    </div>

    <div v-else class="flex min-w-0 flex-col gap-16px">
      <DocumentOptions
        v-model:mode="mode"
        v-model:project-id="defaultProjectId"
        v-model:assignee-id="defaultAssigneeId"
        v-model:create-worklogs="createWorklogs"
        phase="commit"
        :llm-available="llmAvailable"
      />
      <DocumentPreview
        v-model:checked-keys="checkedKeys"
        :result="result"
        :entries="entries"
        :warning-count="warningCount"
        :submitting="submitting"
        @patch="patchEntry"
        @reset="reset"
        @submit="submit"
      />
    </div>
  </div>
</template>

<style scoped></style>
