<script setup lang="ts">
import { computed, ref } from 'vue';
import { createDocumentColumns } from './table-columns';
import type { EditableDocumentEntry, EditableDocumentEntryPatch } from './types';

defineOptions({
  name: 'DocumentPreview'
});

const props = withDefaults(
  defineProps<{
    result: Api.Document.ParseResult;
    entries: EditableDocumentEntry[];
    warningCount: number;
    submitting: boolean;
    resetLabel?: string;
    showReset?: boolean;
  }>(),
  {
    resetLabel: '换一份',
    showReset: true
  }
);

const checkedKeys = defineModel<number[]>('checkedKeys', { required: true });

const emit = defineEmits<{
  patch: [key: number, patch: EditableDocumentEntryPatch];
  reset: [];
  submit: [];
}>();

const keyword = ref('');
const columns = createDocumentColumns({
  onPatch: (row, patch) => emit('patch', row.key, patch)
});
const visibleEntries = computed(() => {
  const query = keyword.value.trim().toLowerCase();

  if (!query) return props.entries;

  return props.entries.filter(entry =>
    [entry.title, entry.description, entry.source, entry.group, entry.warning]
      .filter(Boolean)
      .some(value => value?.toLowerCase().includes(query))
  );
});
const checkedEntries = computed(() => props.entries.filter(entry => checkedKeys.value.includes(entry.key)));
const selectedWarningCount = computed(() => checkedEntries.value.filter(entry => entry.warning).length);
const worklogPreview = computed(
  () => checkedEntries.value.filter(entry => entry.work_days && entry.work_days > 0).length
);
const imageCount = computed(() => props.entries.reduce((total, entry) => total + entry.images.length, 0));
const engineLabel = computed(() => (props.result.source === 'llm' ? '大模型结构化' : '内置规则解析'));
const allSelected = computed(() => Boolean(props.entries.length) && checkedKeys.value.length === props.entries.length);
const tableThemeOverrides = { borderColor: 'var(--th-line)' };

function rowKey(row: EditableDocumentEntry) {
  return row.key;
}

function updateCheckedKeys(keys: Array<string | number>) {
  checkedKeys.value = keys as number[];
}

function selectAll() {
  checkedKeys.value = props.entries.map(entry => entry.key);
}

function selectWarnings() {
  keyword.value = '';
  checkedKeys.value = props.entries.filter(entry => entry.warning).map(entry => entry.key);
}

function clearSelection() {
  checkedKeys.value = [];
}

function requestReset() {
  window.$dialog?.warning({
    title: '放弃这份解析结果？',
    content: '当前预览里的勾选和修改不会保存。',
    positiveText: '放弃并重选',
    negativeText: '继续核对',
    onPositiveClick: () => emit('reset')
  });
}
</script>

<template>
  <div class="flex min-w-0 flex-col gap-14px">
    <section class="card min-w-0 overflow-hidden">
      <div class="flex flex-wrap items-start gap-x-16px gap-y-12px px-20px py-16px max-sm:px-14px">
        <span class="grid h-38px w-38px shrink-0 place-items-center rd-11px bg-primary-soft text-20px text-primary">
          <SvgIcon icon="mdi:file-document-check-outline" />
        </span>
        <div class="min-w-0 flex-1">
          <div class="flex flex-wrap items-center gap-7px">
            <h2 class="m-0 max-w-620px truncate text-15px font-600 text-ink" :title="result.filename">
              {{ result.filename }}
            </h2>
            <NTag size="small" :bordered="false">{{ engineLabel }}</NTag>
            <NTag v-if="selectedWarningCount" size="small" :bordered="false" type="warning">
              {{ selectedWarningCount }} 条待核对
            </NTag>
          </div>
          <div class="mt-7px flex flex-wrap items-center gap-x-14px gap-y-5px text-11px text-muted">
            <span>{{ result.file_type.toUpperCase() }} · {{ result.char_count.toLocaleString('zh-CN') }} 字符</span>
            <span>解析 {{ result.entry_count }} 条</span>
            <span>已勾选 {{ checkedEntries.length }} 条</span>
            <span v-if="warningCount">需确认 {{ warningCount }} 条</span>
            <span v-if="imageCount">附带 {{ imageCount }} 张图片</span>
            <span v-if="worklogPreview">将写 {{ worklogPreview }} 笔工时</span>
          </div>
        </div>
        <div class="ml-auto flex shrink-0 flex-wrap items-center gap-8px max-sm:ml-0 max-sm:w-full max-sm:justify-end">
          <NButton v-if="showReset" :disabled="submitting" @click="requestReset">
            <template #icon><SvgIcon icon="mdi:restart" /></template>
            {{ resetLabel }}
          </NButton>
          <NButton type="primary" :disabled="!checkedEntries.length" :loading="submitting" @click="emit('submit')">
            <template #icon><SvgIcon icon="mdi:database-arrow-right-outline" /></template>
            生成 {{ checkedEntries.length }} 条记录
          </NButton>
        </div>
      </div>

      <ul
        v-if="result.warnings.length"
        class="m-0 max-h-120px list-none overflow-y-auto border-t border-warn/20 bg-warn-soft px-20px py-10px text-12px leading-relaxed text-warn"
      >
        <li v-for="(warning, index) in result.warnings" :key="index" class="flex gap-7px">
          <SvgIcon icon="mdi:alert-circle-outline" class="mt-2px shrink-0 text-14px" />
          <span>{{ warning }}</span>
        </li>
      </ul>
    </section>

    <section class="card flex min-w-0 flex-col overflow-hidden">
      <div class="flex flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NInput
          v-model:value="keyword"
          clearable
          size="small"
          class="w-240px max-sm:w-full"
          placeholder="搜索标题、记录内容、来源或提示"
        >
          <template #prefix><SvgIcon icon="mdi:magnify" class="text-15px text-muted" /></template>
        </NInput>
        <span class="text-11px text-muted">
          {{ keyword ? `显示 ${visibleEntries.length} / ${entries.length} 条` : `共 ${entries.length} 条` }}
        </span>

        <div class="ml-auto flex flex-wrap items-center gap-6px max-sm:ml-0 max-sm:w-full">
          <NButton size="small" quaternary :disabled="allSelected || !entries.length" @click="selectAll">全选</NButton>
          <NButton size="small" quaternary :disabled="!warningCount" @click="selectWarnings">只选需确认</NButton>
          <NButton size="small" quaternary :disabled="!checkedKeys.length" @click="clearSelection">清空</NButton>
        </div>
      </div>

      <div class="min-w-0 px-16px py-14px max-sm:px-10px">
        <div class="min-w-0 overflow-hidden rd-8px border border-line">
          <NDataTable
            size="small"
            :bordered="false"
            :single-line="false"
            :data="visibleEntries"
            :columns="columns"
            :checked-row-keys="checkedKeys"
            :row-key="rowKey"
            :scroll-x="1217"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
            max-height="62vh"
            @update:checked-row-keys="updateCheckedKeys"
          >
            <template #empty>
              <div class="flex flex-col items-center gap-8px px-20px py-36px text-center">
                <SvgIcon
                  :icon="entries.length ? 'mdi:text-search' : 'mdi:file-question-outline'"
                  class="text-28px text-muted"
                />
                <p class="m-0 text-13px font-500 text-ink">
                  {{ entries.length ? '没有匹配的解析条目' : '这份文件没有解析出条目' }}
                </p>
                <p class="m-0 text-11px leading-relaxed text-muted">
                  {{
                    entries.length
                      ? '换个关键词，或清空搜索继续核对。'
                      : '可以换一种解析方式重试，或把正文直接贴进记录台账的快速记录。'
                  }}
                </p>
                <NButton
                  v-if="!entries.length && showReset"
                  size="small"
                  class="mt-4px"
                  @click="requestReset"
                >
                  {{ resetLabel }}
                </NButton>
              </div>
            </template>
          </NDataTable>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped></style>
