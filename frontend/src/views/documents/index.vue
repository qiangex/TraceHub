<script setup lang="ts">
import { computed, h, onMounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import { NInput, NInputNumber, NSelect, NTag } from 'naive-ui';
import type { UploadCustomRequestOptions } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { ITEM_STATUSES, ITEM_TYPES } from '@/constants/business';
import { commitDocument, parseDocument } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

/**
 * 文档导入：上传 Word / Markdown / Excel → 解析成记录草稿 → 人工确认 → 生成记录。
 *
 * 解析是两层的：内置规则先上（Markdown 的 `## 日期 + - [x] 条目`、Excel 的表头映射吃得很准），
 * 切不动才找大模型。所以预览这一步不能省 —— 机器切分一定有偏差，入库前必须有人过一眼。
 */
interface EditableEntry extends Api.Document.ParsedEntry {
  /** 客户端行号，只用于表格选中 */
  key: number;
  /** 顺带报一笔工时，默认取条目自带的人天 */
  work_days: number | null;
}

const router = useRouter();
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const mode = ref<Api.Document.Mode>('auto');
const result = ref<Api.Document.ParseResult | null>(null);
const entries = ref<EditableEntry[]>([]);
const checkedKeys = ref<number[]>([]);
const submitting = ref(false);

const defaultProjectId = ref<number | null>(null);
const defaultAssigneeId = ref<number | null>(null);
const createWorklogs = ref(true);

const typeOptions = ITEM_TYPES.map(entry => ({ label: entry.label, value: entry.value }));
const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));
const modeOptions = [
  { label: '自动（先规则，切不动用大模型）', value: 'auto' as const },
  { label: '只用内置规则', value: 'rule' as const },
  { label: '直接用大模型', value: 'ai' as const }
];

const engineLabel = computed(() => {
  if (!result.value) return '';
  return result.value.source === 'llm' ? '大模型结构化' : '内置规则解析';
});

const checkedEntries = computed(() => entries.value.filter(entry => checkedKeys.value.includes(entry.key)));

/** 选中行里有多少条会顺带报工时 */
const worklogPreview = computed(
  () => checkedEntries.value.filter(entry => entry.work_days && entry.work_days > 0).length
);

const columns = computed<NaiveUI.TableColumn<EditableEntry>[]>(() => [
  { type: 'selection' },
  {
    title: '标题',
    key: 'title',
    minWidth: 300,
    render: row =>
      h(NInput, {
        value: row.title,
        size: 'small',
        'onUpdate:value': (value: string) => (row.title = value)
      })
  },
  {
    title: '类型',
    key: 'type',
    width: 108,
    render: row =>
      h(NSelect, {
        value: row.type,
        size: 'small',
        options: typeOptions,
        'onUpdate:value': (value: Api.Item.Type) => (row.type = value)
      })
  },
  {
    title: '状态',
    key: 'status',
    width: 108,
    render: row =>
      h(NSelect, {
        value: row.status,
        size: 'small',
        options: statusOptions,
        'onUpdate:value': (value: Api.Item.Status) => (row.status = value)
      })
  },
  {
    title: '估点',
    key: 'estimated_days',
    width: 104,
    render: row =>
      h(NInputNumber, {
        value: row.estimated_days ?? null,
        size: 'small',
        min: 0,
        step: 0.5,
        'onUpdate:value': (value: number | null) => (row.estimated_days = value)
      })
  },
  {
    title: '顺带报工',
    key: 'work_days',
    width: 112,
    render: row =>
      h(NInputNumber, {
        value: row.work_days,
        size: 'small',
        min: 0,
        step: 0.5,
        placeholder: '不报',
        'onUpdate:value': (value: number | null) => (row.work_days = value)
      })
  },
  {
    title: '文档日期',
    key: 'dates',
    width: 160,
    render: row => {
      const text = [row.occurred_on, row.completed_on ? `完成 ${row.completed_on}` : null].filter(Boolean).join(' → ');
      return h('span', { class: 'text-12px text-muted' }, text || '—');
    }
  },
  {
    title: '需要确认',
    key: 'warning',
    width: 220,
    render: row =>
      row.warning
        ? h(NTag, { type: 'warning', size: 'small', bordered: false }, { default: () => row.warning })
        : h('span', { class: 'text-12px text-muted' }, '—')
  }
]);

function rowKey(row: EditableEntry) {
  return row.key;
}

async function handleUpload(options: UploadCustomRequestOptions) {
  const raw = options.file.file;
  if (!raw) return;

  startLoading();
  try {
    const { data, error } = await parseDocument(raw, { projectId: defaultProjectId.value, mode: mode.value });
    if (error || !data) return;

    result.value = data;
    entries.value = data.entries.map((entry, index) => ({
      ...entry,
      key: index,
      work_days: entry.days ?? null
    }));
    checkedKeys.value = entries.value.map(entry => entry.key);
    options.onFinish();
  } finally {
    endLoading();
  }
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
      <aside class="card-pad w-full shrink-0 lg:w-260px">
        <label class="field-label">解析方式</label>
        <NSelect v-model:value="mode" class="w-full" :options="modeOptions" />
        <p class="mt-8px mb-0 text-11px leading-relaxed text-muted">
          需求文档不一定有固定格式。内置规则先上，切不动再交给大模型；
          <span class="font-600">
            {{ result?.llm_available ? '当前已接入大模型。' : '当前未配置大模型，只有规则可用。' }}
          </span>
        </p>

        <div class="my-16px h-1px bg-line" />

        <label class="field-label">默认归属项目</label>
        <NSelect
          v-model:value="defaultProjectId"
          class="w-full"
          :options="metaStore.projectOptions"
          placeholder="条目自己带项目时以条目为准"
          clearable
        />

        <div class="my-16px h-1px bg-line" />

        <label class="field-label">默认负责人</label>
        <NSelect
          v-model:value="defaultAssigneeId"
          class="w-full"
          :options="metaStore.userOptions"
          placeholder="不指定"
          clearable
        />

        <div class="my-16px h-1px bg-line" />

        <label class="flex cursor-pointer items-center gap-8px text-13px text-ink">
          <NSwitch v-model:value="createWorklogs" size="small" />
          按人天同时记工时
        </label>
        <p class="mt-8px mb-0 text-11px leading-relaxed text-muted">
          文档里写了「N天」的条目会顺手记一笔报工，方便后面直接做工时上报。
        </p>
      </aside>

      <div class="min-w-0 flex flex-1 flex-col gap-16px">
        <section v-if="!result" class="card">
          <NUpload
            multiple
            :show-file-list="false"
            :custom-request="handleUpload"
            accept=".md,.markdown,.txt,.docx,.xlsx"
          >
            <NUploadDragger>
              <div class="flex flex-col items-center gap-8px py-32px">
                <SvgIcon icon="mdi:file-document-arrow-right-outline" class="text-36px text-primary" />
                <p class="m-0 text-14px font-600 text-ink">点这里选择文件，或把文件拖进来</p>
                <p class="m-0 text-12px text-muted">支持 Markdown / 纯文本 / Word(.docx) / Excel(.xlsx)</p>
              </div>
            </NUploadDragger>
          </NUpload>

          <ul class="mt-16px mb-0 list-none p-0 text-12px leading-relaxed text-muted">
            <li>· `.doc` / `.xls` 是二进制老格式，读不出内容，请在 Office / WPS 里另存为 `.docx` / `.xlsx`。</li>
            <li>· 解析结果只是草稿，标了「需要确认」的行请逐条核对后再入库。</li>
            <li>· 文档里写明的日期会回填成记录的创建 / 完成时间，不会全挤在导入当天。</li>
          </ul>
        </section>

        <template v-else>
          <section class="card px-20px py-16px">
            <div class="flex flex-wrap items-center gap-10px">
              <h3 class="m-0 text-15px font-600 text-ink">{{ result.filename }}</h3>
              <NTag size="small" :bordered="false">{{ engineLabel }}</NTag>
              <span class="text-12px text-muted">
                解析出 {{ result.entry_count }} 条 · 已勾选 {{ checkedEntries.length }} 条
              </span>
              <span v-if="createWorklogs && worklogPreview" class="text-12px text-muted">
                将同时写 {{ worklogPreview }} 笔工时
              </span>
              <!-- 操作跟着结果走：只有解析出内容之后才需要「换一份 / 生成」 -->
              <div class="ml-auto flex shrink-0 items-center gap-8px">
                <NButton :disabled="loading" @click="reset">
                  <template #icon><SvgIcon icon="mdi:restart" /></template>
                  换一份
                </NButton>
                <NButton type="primary" :disabled="!checkedEntries.length" :loading="submitting" @click="submit">
                  生成 {{ checkedEntries.length }} 条记录
                </NButton>
              </div>
            </div>

            <ul
              v-if="result.warnings.length"
              class="mt-12px mb-0 max-h-120px list-none overflow-y-auto p-0 text-12px leading-relaxed text-warn"
            >
              <li v-for="(warning, index) in result.warnings" :key="index">· {{ warning }}</li>
            </ul>
          </section>

          <section class="card overflow-hidden">
            <NDataTable
              size="small"
              :bordered="false"
              :data="entries"
              :columns="columns"
              :checked-row-keys="checkedKeys"
              :row-key="rowKey"
              :scroll-x="1120"
              :pagination="false"
              max-height="60vh"
              @update:checked-row-keys="(keys: Array<string | number>) => (checkedKeys = keys as number[])"
            />
          </section>
        </template>
      </div>
    </div>
  </div>
</template>

<style scoped></style>
