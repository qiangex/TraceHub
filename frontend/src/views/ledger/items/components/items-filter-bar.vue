<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_PRIORITIES, ITEM_STATUSES, ITEM_TYPE_OPTIONS } from '@/constants/item';
import { useMetaStore } from '@/store/modules/meta';
import type { LedgerFilterState } from '@/hooks/business/use-ledger';

defineOptions({
  name: 'ItemsFilterBar'
});

/** 台账查询条：常用状态与优先级做成快捷标签，其余条件收在紧凑的下拉里。 */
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
/** 0 是后端约定的“未归类”筛选值，不塞进 meta store，避免批量修改误用。 */
const projectOptions = computed(() => [...metaStore.projectOptions, { label: '未归类', value: 0 }]);

function toggleStatus(status: Api.Item.Status) {
  const next = props.filters.status.includes(status)
    ? props.filters.status.filter(entry => entry !== status)
    : [...props.filters.status, status];

  emit('patch', { status: next });
}

function togglePriority(priority: Api.Item.Priority) {
  const next = props.filters.priority.includes(priority)
    ? props.filters.priority.filter(entry => entry !== priority)
    : [...props.filters.priority, priority];

  emit('patch', { priority: next });
}
</script>

<template>
  <div class="ledger-filters">
    <div class="ledger-filters__primary">
      <div class="ledger-search">
        <span class="ledger-search__icon"><SvgIcon icon="mdi:magnify" /></span>
        <NInput
          :value="props.filters.keyword"
          class="ledger-search__input"
          size="small"
          placeholder="搜索标题、记录内容或录入原文"
          clearable
          @update:value="value => emit('patch', { keyword: value })"
        />
      </div>

      <div class="ledger-filter-field ledger-filter-field--project">
        <NSelect
          :value="props.filters.project_id"
          size="small"
          :options="projectOptions"
          placeholder="全部项目"
          aria-label="项目"
          clearable
          filterable
          @update:value="value => emit('patch', { project_id: value })"
        />
      </div>

      <div class="ledger-filter-field ledger-filter-field--type">
        <NSelect
          :value="props.filters.type"
          size="small"
          :options="ITEM_TYPE_OPTIONS"
          placeholder="全部类型"
          aria-label="类型"
          multiple
          clearable
          :max-tag-count="1"
          @update:value="value => emit('patch', { type: value })"
        />
      </div>

      <div class="ledger-filter-field ledger-filter-field--assignee">
        <NSelect
          :value="props.filters.assignee_id"
          size="small"
          :options="metaStore.userOptions"
          :placeholder="props.assigneeLocked ? '当前登录用户' : '全部成员'"
          aria-label="负责人"
          clearable
          filterable
          :disabled="props.assigneeLocked"
          @update:value="value => emit('patch', { assignee_id: value })"
        />
      </div>

      <button
        type="button"
        class="ledger-reset"
        :disabled="!canReset"
        aria-label="重置筛选"
        title="清除全部筛选并回到全部记录"
        @click="emit('reset')"
      >
        <SvgIcon icon="mdi:backup-restore" />
        重置
      </button>

      <div class="ml-auto flex flex-wrap items-center gap-6px">
        <slot name="actions" />
      </div>
    </div>

    <div class="ledger-filters__secondary">
      <div class="ledger-chip-group" role="group" aria-label="状态">
        <button
          v-for="status in ITEM_STATUSES"
          :key="status.value"
          type="button"
          class="ledger-filter-chip"
          :class="{ 'is-active': props.filters.status.includes(status.value) }"
          :aria-pressed="props.filters.status.includes(status.value)"
          @click="toggleStatus(status.value)"
        >
          <i :style="{ background: status.color }" />
          {{ status.label }}
        </button>
      </div>

      <span class="ledger-filters__divider" />

      <div class="ledger-chip-group" role="group" aria-label="优先级">
        <button
          v-for="priority in ITEM_PRIORITIES"
          :key="priority.value"
          type="button"
          class="ledger-filter-chip ledger-filter-chip--priority"
          :class="{ 'is-active': props.filters.priority.includes(priority.value) }"
          :aria-pressed="props.filters.priority.includes(priority.value)"
          @click="togglePriority(priority.value)"
        >
          <i :style="{ background: priority.color }" />
          {{ priority.label }}
        </button>
      </div>
    </div>

    <div v-if="extraRangeLabels.length" class="ledger-filters__range">
      <span class="ledger-filters__range-label">
        <SvgIcon icon="mdi:link-variant" />
        外部条件
      </span>
      <span v-for="line in extraRangeLabels" :key="line">{{ line }}</span>
    </div>
  </div>
</template>

