<script setup lang="ts">
import { ITEM_STATUS_OPTIONS, ITEM_TYPE_OPTIONS } from '@/constants/business';
import { useMetaStore } from '@/store/modules/meta';
import type { LedgerFilterState } from '@/hooks/business/ledger';

defineOptions({
  name: 'LedgerFilterBar'
});

/** 台账的查询条；props 只读，条件变更抛 patch / reset 事件。 */
const props = defineProps<{
  filters: LedgerFilterState;
  extraRangeLabels: string[];
  canReset: boolean;
  assigneeLocked?: boolean;
}>();

const emit = defineEmits<{
  patch: [patch: Partial<LedgerFilterState>];
  reset: [];
}>();

const metaStore = useMetaStore();
const typeOptions = ITEM_TYPE_OPTIONS;
const statusOptions = ITEM_STATUS_OPTIONS;
</script>

<template>
  <div class="flex flex-col gap-10px px-16px py-12px">
    <div class="grid grid-cols-2 items-end gap-x-12px gap-y-10px lg:flex lg:flex-wrap">
      <div class="col-span-2 min-w-0 lg:min-w-260px lg:flex-1">
        <div class="flex flex-col gap-5px">
          <span class="field-label">关键词</span>
          <NInput
            :value="props.filters.q"
            class="w-full"
            size="small"
            placeholder="搜索标题、记录内容或录入原文"
            clearable
            @update:value="value => emit('patch', { q: value })"
          >
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
      </div>

      <div class="flex min-w-0 flex-col gap-5px lg:w-150px">
        <span class="field-label">项目</span>
        <NSelect
          :value="props.filters.project_id"
          class="w-full"
          size="small"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
          clearable
          filterable
          @update:value="value => emit('patch', { project_id: value })"
        />
      </div>

      <div class="flex min-w-0 flex-col gap-5px lg:w-160px">
        <span class="field-label">类型</span>
        <NSelect
          :value="props.filters.type"
          class="w-full"
          size="small"
          :options="typeOptions"
          placeholder="全部类型"
          multiple
          clearable
          :max-tag-count="1"
          @update:value="value => emit('patch', { type: value })"
        />
      </div>

      <div class="flex min-w-0 flex-col gap-5px lg:w-160px">
        <span class="field-label">状态</span>
        <NSelect
          :value="props.filters.status"
          class="w-full"
          size="small"
          :options="statusOptions"
          placeholder="全部状态"
          multiple
          clearable
          :max-tag-count="1"
          @update:value="value => emit('patch', { status: value })"
        />
      </div>

      <div class="flex min-w-0 flex-col gap-5px lg:w-140px">
        <span class="field-label">负责人</span>
        <NSelect
          :value="props.filters.assignee_id"
          class="w-full"
          size="small"
          :options="metaStore.userOptions"
          :placeholder="props.assigneeLocked ? '当前登录用户' : '全部成员'"
          clearable
          filterable
          :disabled="props.assigneeLocked"
          @update:value="value => emit('patch', { assignee_id: value })"
        />
      </div>

      <NButton
        class="col-span-2 justify-self-start lg:ml-auto"
        size="small"
        secondary
        :disabled="!canReset"
        @click="emit('reset')"
      >
        <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
        重置筛选
      </NButton>
    </div>

    <div v-if="extraRangeLabels.length" class="flex flex-wrap items-center gap-8px">
      <span class="rd-6px bg-warn-soft px-8px py-2px text-11px font-500 text-warn">外部条件</span>
      <span v-for="line in extraRangeLabels" :key="line" class="text-11px tabular-nums text-muted">{{ line }}</span>
    </div>
  </div>
</template>

<style scoped></style>
