<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_STATUSES, ITEM_STATUS_OPTIONS, labelOf } from '@/constants/business';
import { useMetaStore } from '@/store/modules/meta';
import { batchHasChanges } from './batch-draft';
import type { BatchDraft } from './batch-draft';

defineOptions({
  name: 'LedgerBatchBar'
});

const props = defineProps<{
  count: number;
  pending: boolean;
  deleting: boolean;
  draft: BatchDraft;
}>();

const emit = defineEmits<{
  patch: [patch: Partial<BatchDraft>];
  submit: [summary: string];
  delete: [];
  clear: [];
}>();

const metaStore = useMetaStore();
const statusOptions = ITEM_STATUS_OPTIONS;
const CLEAR_ASSIGNEE = -1;

const assigneeOptions = computed(() => [{ label: '清空负责人', value: CLEAR_ASSIGNEE }, ...metaStore.userOptions]);
const assigneeValue = computed(() => (props.draft.clear_assignee ? CLEAR_ASSIGNEE : props.draft.assignee_id));

const changes = computed(() => {
  const lines: string[] = [];

  if (props.draft.status) {
    lines.push(`状态改为「${labelOf(ITEM_STATUSES, props.draft.status)}」`);
  }

  if (props.draft.project_id !== null) {
    const name = metaStore.projectOptions.find(option => option.value === props.draft.project_id)?.label;
    if (name) lines.push(`项目改为「${name}」并同步归属部门`);
  }

  if (props.draft.clear_assignee) {
    lines.push('清空负责人');
  } else if (props.draft.assignee_id !== null) {
    const name = metaStore.userOptions.find(option => option.value === props.draft.assignee_id)?.label;
    if (name) lines.push(`负责人改为「${name}」`);
  }

  const tagNames = props.draft.add_tag_ids
    .map(id => metaStore.tagOptions.find(option => option.value === id)?.label)
    .filter((name): name is string => Boolean(name));

  if (tagNames.length) lines.push(`添加标签「${tagNames.join('、')}」`);

  return lines;
});

const hasChanges = computed(() => batchHasChanges(props.draft) && changes.value.length > 0);

function changeAssignee(value: number | null) {
  if (value === CLEAR_ASSIGNEE) {
    emit('patch', { assignee_id: null, clear_assignee: true });
    return;
  }

  emit('patch', { assignee_id: value, clear_assignee: false });
}

function submit() {
  if (!hasChanges.value || props.pending) return;

  emit('submit', changes.value.map(line => `· ${line}`).join('\n'));
}
</script>

<template>
  <div class="ledger-batch-bar">
    <div class="ledger-batch-bar__main">
      <span class="ledger-batch-bar__count">
        <SvgIcon icon="mdi:checkbox-multiple-marked-outline" />
        已选 <strong>{{ count }}</strong> 条
      </span>

      <NSelect
        :value="props.draft.status"
        class="w-136px"
        size="small"
        :options="statusOptions"
        :disabled="pending"
        placeholder="状态（不变）"
        clearable
        @update:value="value => emit('patch', { status: value })"
      />
      <NSelect
        :value="props.draft.project_id"
        class="w-160px"
        size="small"
        :options="metaStore.projectOptions"
        :disabled="pending"
        placeholder="项目（不变）"
        clearable
        filterable
        @update:value="value => emit('patch', { project_id: value })"
      />
      <NSelect
        :value="assigneeValue"
        class="w-152px"
        size="small"
        :options="assigneeOptions"
        :disabled="pending"
        placeholder="负责人（不变）"
        clearable
        @update:value="changeAssignee"
      />
      <NSelect
        :value="props.draft.add_tag_ids"
        class="w-168px"
        size="small"
        :options="metaStore.tagOptions"
        :disabled="pending"
        placeholder="添加标签（可多选）"
        multiple
        clearable
        filterable
        :max-tag-count="1"
        @update:value="value => emit('patch', { add_tag_ids: value })"
      />

      <div class="ml-auto flex flex-wrap items-center gap-8px max-sm:w-full max-sm:justify-end">
        <NButton size="small" type="primary" :disabled="!hasChanges || deleting" :loading="pending" @click="submit">
          <template #icon><SvgIcon icon="mdi:check-all" /></template>
          提交修改
        </NButton>
        <NButton
          size="small"
          secondary
          type="error"
          :disabled="pending || deleting"
          :loading="deleting"
          @click="emit('delete')"
        >
          <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
          删除所选
        </NButton>
        <NButton size="small" quaternary :disabled="pending || deleting" @click="emit('clear')">
          <template #icon><SvgIcon icon="mdi:close" /></template>
          取消
        </NButton>
      </div>
    </div>

    <div v-if="hasChanges" class="ledger-batch-bar__changes">
      <span>待提交</span>
      <span>{{ changes.join('；') }}</span>
    </div>
  </div>
</template>

<style scoped>
.ledger-batch-bar {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow: hidden;
  border: 1px solid color-mix(in srgb, rgb(var(--primary-color)) 25%, var(--th-line));
  border-radius: 11px;
  padding: 10px 13px;
  background:
    linear-gradient(90deg, color-mix(in srgb, rgb(var(--primary-color)) 7%, var(--th-panel)), var(--th-panel) 72%);
  box-shadow:
    0 1px 2px rgb(15 27 45 / 0.03),
    0 12px 28px -28px rgb(15 27 45 / 0.5);
}

.ledger-batch-bar::before {
  position: absolute;
  inset: 0 auto 0 0;
  width: 3px;
  background: rgb(var(--primary-color));
  content: '';
}

.ledger-batch-bar__main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.ledger-batch-bar__count {
  display: inline-flex;
  height: 28px;
  align-items: center;
  gap: 5px;
  border-radius: 7px;
  padding: 0 9px;
  background: color-mix(in srgb, rgb(var(--primary-color)) 10%, var(--th-panel));
  color: rgb(var(--primary-color));
  font-size: 11.5px;
  white-space: nowrap;
}

.ledger-batch-bar__count strong {
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.ledger-batch-bar__count svg {
  font-size: 14px;
}

.ledger-batch-bar__changes {
  display: flex;
  gap: 7px;
  border-top: 1px dashed color-mix(in srgb, rgb(var(--primary-color)) 18%, var(--th-line));
  padding-top: 7px;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.55;
}

.ledger-batch-bar__changes span:first-child {
  flex: none;
  color: rgb(var(--primary-color));
  font-weight: 600;
}

@media (max-width: 640px) {
  .ledger-batch-bar__count {
    width: 100%;
  }

  .ledger-batch-bar__changes {
    flex-direction: column;
    gap: 2px;
  }
}
</style>
