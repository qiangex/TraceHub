<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { commitDocument } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';
import DocumentOptions from './modules/document-options.vue';
import DocumentPreview from './modules/document-preview.vue';
import DocumentUpload from './modules/document-upload.vue';
import type { EditableDocumentEntry } from './modules/types';

/**
 * 文档导入：上传 Word / Markdown / Excel → 解析成记录草稿 → 人工确认 → 生成记录。
 *
 * 解析是两层的：内置规则先上，切不动才找大模型。预览这一步不能省，
 * 机器切分一定有偏差，入库前必须有人过一眼。
 */
const router = useRouter();
const metaStore = useMetaStore();

const mode = ref<Api.Document.Mode>('auto');
const result = ref<Api.Document.ParseResult | null>(null);
const entries = ref<EditableDocumentEntry[]>([]);
const checkedKeys = ref<number[]>([]);
const submitting = ref(false);
const defaultProjectId = ref<number | null>(null);
const defaultAssigneeId = ref<number | null>(null);
const createWorklogs = ref(true);

const llmAvailable = computed(() => result.value?.llm_available ?? false);
const checkedEntries = computed(() => entries.value.filter(entry => checkedKeys.value.includes(entry.key)));
const worklogPreview = computed(
  () => checkedEntries.value.filter(entry => entry.work_days && entry.work_days > 0).length
);

function handleParsed(parsed: Api.Document.ParseResult) {
  result.value = parsed;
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
    const { data, error } = await commitDocument({
      project_id: defaultProjectId.value,
      assignee_id: defaultAssigneeId.value,
      create_worklogs: createWorklogs.value,
      entries: checkedEntries.value.map(entry => ({
        title: entry.title,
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
        work_days: createWorklogs.value ? entry.work_days : null,
        work_date: entry.occurred_on
      }))
    });

    if (error || !data) return;

    window.$message?.success(
      `已生成 ${data.created} 条记录${data.worklogs ? `，同时报了 ${data.worklogs} 笔工时` : ''}`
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

  const worklogText = createWorklogs.value && worklogPreview.value ? `，并写入 ${worklogPreview.value} 笔工时` : '';

  window.$dialog?.warning({
    title: '确认生成记录',
    content: `确认将 ${checkedEntries.value.length} 条解析结果生成记录${worklogText}？生成后仍需在台账里核对和调整。`,
    positiveText: '确认生成',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}

function reset() {
  result.value = null;
  entries.value = [];
  checkedKeys.value = [];
}

onMounted(() => metaStore.load());
</script>

<template>
  <div class="flex flex-col">
    <div class="flex flex-col gap-16px lg:flex-row lg:items-start lg:gap-20px">
      <DocumentOptions
        v-model:mode="mode"
        v-model:project-id="defaultProjectId"
        v-model:assignee-id="defaultAssigneeId"
        v-model:create-worklogs="createWorklogs"
        :llm-available="llmAvailable"
      />

      <div class="min-w-0 flex flex-1 flex-col gap-16px">
        <DocumentUpload v-if="!result" :mode="mode" :project-id="defaultProjectId" @parsed="handleParsed" />
        <DocumentPreview
          v-else
          v-model:checked-keys="checkedKeys"
          :result="result"
          :entries="entries"
          :submitting="submitting"
          @reset="reset"
          @submit="submit"
        />
      </div>
    </div>
  </div>
</template>

<style scoped></style>
