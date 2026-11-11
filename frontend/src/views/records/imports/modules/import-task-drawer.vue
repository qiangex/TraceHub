<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { commitImportTask, fetchImportTask, retryImportTask } from '@/service/api';
import { formatDateTime } from '@/utils/common';
import RecordDrawer from '@/components/custom/record-drawer.vue';
import DocumentOptions from './document-options.vue';
import DocumentPreview from './document-preview.vue';
import type { EditableDocumentEntry, EditableDocumentEntryPatch } from './types';

defineOptions({ name: 'ImportTaskDrawer' });

const props = defineProps<{
  taskId: number | null;
}>();

const emit = defineEmits<{ changed: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const router = useRouter();

const detail = ref<Api.ImportTask.Detail | null>(null);
const loading = ref(false);
const submitting = ref(false);
const retrying = ref(false);
const result = ref<Api.Document.ParseResult | null>(null);
const entries = ref<EditableDocumentEntry[]>([]);
const checkedKeys = ref<number[]>([]);
const recordDrawerVisible = ref(false);
const recordItemId = ref<number | null>(null);
const mode = ref<Api.Document.Mode>('auto');
const projectId = ref<number | null>(null);
const assigneeId = ref<number | null>(null);
const createWorklogs = ref(true);
let pollTimer: ReturnType<typeof setTimeout> | undefined;
let requestSequence = 0;
let appliedTaskId: number | null = null;

const RUNNING_STATUSES: Api.ImportTask.Status[] = ['queued', 'parsing', 'committing'];
const STATUS_TYPES: Record<
  Api.ImportTask.Status,
  'default' | 'info' | 'success' | 'warning' | 'error'
> = {
  queued: 'default',
  parsing: 'info',
  awaiting_confirmation: 'warning',
  committing: 'info',
  completed: 'success',
  failed: 'error'
};
const checkedEntries = computed(() => entries.value.filter(entry => checkedKeys.value.includes(entry.key)));
const warningCount = computed(() => entries.value.filter(entry => entry.warning).length);
const selectedWarningCount = computed(() => checkedEntries.value.filter(entry => entry.warning).length);
const selectedImageCount = computed(() =>
  checkedEntries.value.reduce((total, entry) => total + entry.images.length, 0)
);
const worklogPreview = computed(
  () => checkedEntries.value.filter(entry => entry.work_days && entry.work_days > 0).length
);
const isEditing = computed(
  () => detail.value?.status === 'awaiting_confirmation' && Boolean(result.value)
);
const isRunning = computed(
  () => Boolean(detail.value) && RUNNING_STATUSES.includes(detail.value?.status as Api.ImportTask.Status)
);

watch(
  [visible, () => props.taskId],
  ([show, taskId]) => {
    clearTimeout(pollTimer);
    if (!show || !taskId) {
      requestSequence += 1;
      detail.value = null;
      result.value = null;
      entries.value = [];
      checkedKeys.value = [];
      appliedTaskId = null;
      return;
    }
    void load(true);
  },
  { immediate: true }
);

async function load(initial = false) {
  const taskId = props.taskId;
  if (!taskId) return;

  clearTimeout(pollTimer);
  const sequence = ++requestSequence;
  if (initial) loading.value = true;
  try {
    const { data, error } = await fetchImportTask(taskId);
    if (sequence !== requestSequence || error || !data) return;

    detail.value = data;
    applyDraft(data);
    if (RUNNING_STATUSES.includes(data.status)) {
      pollTimer = setTimeout(() => void load(), 1600);
    }
  } finally {
    if (sequence === requestSequence) loading.value = false;
  }
}

function applyDraft(task: Api.ImportTask.Detail) {
  if (task.id !== appliedTaskId) {
    appliedTaskId = task.id;
    projectId.value = task.project_id ?? null;
    assigneeId.value = task.assignee_id ?? null;
    createWorklogs.value = task.create_worklogs;
    mode.value = task.mode;
  }
  if (task.status !== 'awaiting_confirmation' || !task.draft) return;
  if (result.value && task.id === appliedTaskId) return;

  result.value = { ...task.draft, filename: task.filename };
  entries.value = task.draft.entries.map((entry, index) => ({
    ...entry,
    key: index,
    work_days: entry.days ?? null
  }));
  checkedKeys.value = entries.value.map(entry => entry.key);
}

function patchEntry(key: number, patch: EditableDocumentEntryPatch) {
  const entry = entries.value.find(item => item.key === key);
  if (entry) Object.assign(entry, patch);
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

  const worklogText =
    createWorklogs.value && worklogPreview.value ? `，并写入 ${worklogPreview.value} 笔工时` : '';
  const imageText = selectedImageCount.value ? `，并写入 ${selectedImageCount.value} 张图片附件` : '';
  const warningText = selectedWarningCount.value
    ? `\n其中 ${selectedWarningCount.value} 条带有解析提示，请确认已经逐条核对。`
    : '';

  window.$dialog?.warning({
    title: '确认生成记录',
    content: `资料：${detail.value?.document_title ?? '—'} V${detail.value?.version_no ?? '—'}\n将生成 ${checkedEntries.value.length} 条记录${imageText}${worklogText}。${warningText}\n\n生成后会固定关联到这份资料的当前任务版本。`,
    contentStyle: { whiteSpace: 'pre-line' },
    positiveText: '确认生成',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}

async function save() {
  if (!props.taskId || submitting.value) return;

  submitting.value = true;
  try {
    const { data, error } = await commitImportTask(props.taskId, {
      project_id: projectId.value,
      assignee_id: assigneeId.value,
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
        work_days:
          createWorklogs.value && entry.work_days && entry.work_days > 0 ? entry.work_days : null,
        work_date: entry.occurred_on,
        image_keys: entry.images.map(image => image.key)
      }))
    });
    if (error || !data) return;

    window.$message?.success(
      `已生成 ${data.created} 条记录${data.attachments ? `，附带 ${data.attachments} 张图片` : ''}${data.worklogs ? `，同时报了 ${data.worklogs} 笔工时` : ''}`
    );
    result.value = null;
    appliedTaskId = null;
    await load();
    emit('changed');
  } finally {
    submitting.value = false;
  }
}

function requestRetry() {
  if (!props.taskId || retrying.value) return;
  window.$dialog?.warning({
    title: '重新解析',
    content: '将丢弃当前草稿并重新读取这份资料版本。已经生成的记录不会受影响。',
    positiveText: '重新解析',
    negativeText: '取消',
    onPositiveClick: async () => {
      retrying.value = true;
      try {
        const { error } = await retryImportTask(props.taskId as number);
        if (error) return;
        window.$message?.success('已重新加入解析队列');
        result.value = null;
        appliedTaskId = null;
        await load(true);
        emit('changed');
      } finally {
        retrying.value = false;
      }
    }
  });
}

function openItem(item: Api.ImportTask.Item) {
  if (!item.item_id) return;
  recordItemId.value = item.item_id;
  recordDrawerVisible.value = true;
}

function close() {
  visible.value = false;
}
</script>

<template>
  <NDrawer v-model:show="visible" width="min(1120px, 100vw)" placement="right">
    <NDrawerContent closable>
      <template #header>
        <div class="flex min-w-0 flex-wrap items-center gap-8px">
          <span class="truncate text-15px font-600 text-ink">
            {{ detail?.document_title ?? '导入任务' }}
          </span>
          <NTag
            v-if="detail"
            size="small"
            :bordered="false"
            :type="STATUS_TYPES[detail.status]"
          >
            {{ detail.display_status }}
          </NTag>
          <span v-if="detail" class="text-11px text-muted">
            来源 V{{ detail.version_no }} · {{ detail.filename }}
          </span>
        </div>
      </template>

      <div v-if="loading && !detail" class="grid min-h-260px place-items-center">
        <NSpin size="small" />
      </div>

      <div v-else-if="!detail" class="grid min-h-260px place-items-center text-center">
        <div class="flex flex-col items-center gap-8px">
          <SvgIcon icon="mdi:file-question-outline" class="text-30px text-muted" />
          <p class="m-0 text-13px font-550 text-ink">没有找到导入任务</p>
        </div>
      </div>

      <div v-else class="flex h-full min-h-0 flex-col gap-14px">
        <section class="card-pad">
          <div class="flex flex-wrap items-start gap-x-20px gap-y-10px">
            <div class="min-w-220px flex-1">
              <div class="flex flex-wrap items-center gap-6px">
                <span class="text-12px font-550 text-ink">任务进度</span>
                <NTag size="tiny" :bordered="false" :type="STATUS_TYPES[detail.status]">
                  {{ detail.display_status }}
                </NTag>
              </div>
              <p class="mt-5px mb-0 text-11px leading-relaxed text-muted">
                创建于 {{ formatDateTime(detail.created_at) }}
                <template v-if="detail.finished_at"> · 完成于 {{ formatDateTime(detail.finished_at) }}</template>
                · 发起人 {{ detail.requester?.display_name ?? '未知' }}
              </p>
            </div>
            <div class="grid grid-cols-2 gap-x-16px gap-y-6px text-11px sm:grid-cols-4">
              <span><b class="text-14px text-ink">{{ detail.entry_count }}</b> 草稿</span>
              <span><b class="text-14px text-success">{{ detail.created_count }}</b> 记录</span>
              <span><b class="text-14px text-ink">{{ detail.worklog_count }}</b> 工时</span>
              <span><b class="text-14px text-ink">{{ detail.attachment_count }}</b> 附件</span>
            </div>
          </div>
        </section>

        <NAlert
          v-if="detail.error"
          type="error"
          :bordered="false"
          title="这个任务没有完成"
        >
          <div class="flex flex-wrap items-center gap-10px">
            <span class="min-w-0 flex-1 whitespace-pre-wrap break-words">{{ detail.error }}</span>
            <NButton size="small" :loading="retrying" @click="requestRetry">重新解析</NButton>
          </div>
        </NAlert>

        <NAlert
          v-if="detail.status === 'awaiting_confirmation' && detail.warning_count"
          type="warning"
          :bordered="false"
        >
          有 {{ detail.warning_count }} 条解析提示需要人工确认；草稿已保存，关闭页面后再次打开仍可继续。
        </NAlert>

        <div v-if="isRunning" class="card grid min-h-220px place-items-center">
          <div class="flex flex-col items-center gap-10px text-center">
            <NSpin size="small" />
            <p class="m-0 text-13px font-550 text-ink">{{ detail.display_status }}</p>
            <span class="text-11px text-muted">
              解析完成后会进入待核对。可以关闭窗口，任务会在后台继续。
            </span>
          </div>
        </div>

        <template v-else-if="isEditing && result">
          <DocumentOptions
            v-model:mode="mode"
            v-model:project-id="projectId"
            v-model:assignee-id="assigneeId"
            v-model:create-worklogs="createWorklogs"
            phase="commit"
            :llm-available="result.llm_available"
          />
          <DocumentPreview
            v-model:checked-keys="checkedKeys"
            :result="result"
            :entries="entries"
            :warning-count="warningCount"
            :submitting="submitting"
            :show-reset="false"
            @patch="patchEntry"
            @submit="submit"
          />
        </template>

        <template v-else-if="detail.status === 'completed'">
          <section class="card flex min-h-0 flex-1 flex-col overflow-hidden">
            <header class="flex shrink-0 flex-wrap items-center gap-8px border-b border-line px-16px py-12px">
              <SvgIcon icon="mdi:text-box-check-outline" class="text-16px text-success" />
              <span class="text-13px font-600 text-ink">生成记录</span>
              <NTag size="small" :bordered="false" type="success">{{ detail.items.length }} 条</NTag>
              <NButton size="tiny" quaternary class="ml-auto" @click="router.push({ name: 'records_ledger' })">
                前往记录台账
              </NButton>
            </header>
            <div v-if="detail.items.length" class="record-items-scroll min-h-0 flex-1 divide-y divide-line overflow-y-auto">
              <button
                v-for="item in detail.items"
                :key="item.id"
                type="button"
                class="flex w-full cursor-pointer items-center gap-10px border-0 bg-transparent px-16px py-11px text-left hover:bg-sunken"
                @click="openItem(item)"
              >
                <span class="w-70px shrink-0 font-mono text-11px text-primary">{{ item.item_code }}</span>
                <span class="min-w-0 flex-1 truncate text-12px text-ink">{{ item.item_title }}</span>
                <SvgIcon
                  v-if="item.item_id"
                  icon="mdi:chevron-right"
                  class="shrink-0 text-15px text-muted"
                />
              </button>
            </div>
            <div v-else class="px-16px py-32px text-center text-12px text-muted">
              任务记录里没有生成记录明细；可能记录已被彻底删除。
            </div>
          </section>
        </template>

        <section v-if="detail.draft?.warnings.length" class="card-pad">
          <div class="mb-8px flex items-center gap-6px text-12px font-550 text-warn">
            <SvgIcon icon="mdi:alert-circle-outline" class="text-15px" />
            文件级提示
          </div>
          <ul class="m-0 list-none space-y-5px p-0 text-11px leading-relaxed text-muted">
            <li v-for="(warning, index) in detail.draft.warnings" :key="index">{{ warning }}</li>
          </ul>
        </section>
      </div>

      <template #footer>
        <div class="flex flex-wrap items-center justify-end gap-8px">
          <NButton
            v-if="detail?.status === 'failed' || detail?.status === 'awaiting_confirmation'"
            class="mr-auto"
            :loading="retrying"
            @click="requestRetry"
          >
            <template #icon><SvgIcon icon="mdi:refresh" /></template>
            重新解析
          </NButton>
          <NButton @click="close">关闭</NButton>
        </div>
      </template>
    </NDrawerContent>
  </NDrawer>

  <RecordDrawer v-model:visible="recordDrawerVisible" :item-id="recordItemId" />
</template>
