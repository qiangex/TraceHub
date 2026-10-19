<script setup lang="ts">
import { computed } from 'vue';
import { createDocumentColumns } from './table-columns';
import type { EditableDocumentEntry } from './types';

defineOptions({
  name: 'DocumentPreview'
});

const props = defineProps<{
  result: Api.Document.ParseResult;
  entries: EditableDocumentEntry[];
  submitting: boolean;
}>();

const checkedKeys = defineModel<number[]>('checkedKeys', { required: true });

const emit = defineEmits<{
  reset: [];
  submit: [];
}>();

const columns = createDocumentColumns();
const checkedEntries = computed(() => props.entries.filter(entry => checkedKeys.value.includes(entry.key)));
const worklogPreview = computed(
  () => checkedEntries.value.filter(entry => entry.work_days && entry.work_days > 0).length
);
const engineLabel = computed(() => (props.result.source === 'llm' ? '大模型结构化' : '内置规则解析'));

function rowKey(row: EditableDocumentEntry) {
  return row.key;
}
</script>

<template>
  <div class="flex flex-col gap-16px">
    <section class="card px-20px py-16px">
      <div class="flex flex-wrap items-center gap-10px">
        <h3 class="m-0 text-15px font-600 text-ink">{{ result.filename }}</h3>
        <NTag size="small" :bordered="false">{{ engineLabel }}</NTag>
        <span class="text-12px text-muted"> 解析出 {{ result.entry_count }} 条 · 已勾选 {{ checkedEntries.length }} 条 </span>
        <span v-if="worklogPreview" class="text-12px text-muted">将同时写 {{ worklogPreview }} 笔工时</span>
        <div class="ml-auto flex shrink-0 items-center gap-8px">
          <NButton :disabled="submitting" @click="emit('reset')">
            <template #icon><SvgIcon icon="mdi:restart" /></template>
            换一份
          </NButton>
          <NButton type="primary" :disabled="!checkedEntries.length" :loading="submitting" @click="emit('submit')">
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
  </div>
</template>

<style scoped></style>
