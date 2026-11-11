<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_STATUSES, ITEM_TYPE_OPTIONS, PRIORITIES } from '@/constants/business';
import { useMetaStore } from '@/store/modules/meta';
import type { LedgerFilterState } from '@/hooks/business/ledger';

defineOptions({
  name: 'LedgerFilterBar'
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
          :value="props.filters.q"
          class="ledger-search__input"
          size="small"
          placeholder="搜索标题、记录内容或录入原文"
          clearable
          @update:value="value => emit('patch', { q: value })"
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
          v-for="priority in PRIORITIES"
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

<style scoped>
.ledger-filters {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 16px 11px;
}

.ledger-filters__primary {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.ledger-search {
  display: flex;
  width: 320px;
  flex: none;
  align-items: center;
  gap: 7px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  padding: 0 9px;
  background: var(--th-panel);
  transition:
    border-color 150ms ease,
    box-shadow 150ms ease;
}

.ledger-search:focus-within {
  border-color: color-mix(in srgb, rgb(var(--primary-color)) 42%, var(--th-line));
  box-shadow: 0 0 0 3px color-mix(in srgb, rgb(var(--primary-color)) 7%, transparent);
}

.ledger-search__icon {
  color: var(--th-muted);
  font-size: 15px;
}

.ledger-search__input {
  min-width: 0;
  flex: 1;
}

.ledger-search :deep(.n-input__border),
.ledger-search :deep(.n-input__state-border) {
  display: none;
}

.ledger-search :deep(.n-input-wrapper) {
  padding-left: 0;
}

.ledger-filter-field {
  display: flex;
  min-width: 126px;
  flex-direction: column;
  gap: 4px;
}

.ledger-filter-field--project {
  width: 148px;
}

.ledger-filter-field--type {
  width: 142px;
}

.ledger-filter-field--assignee {
  width: 132px;
}

.ledger-reset {
  display: inline-flex;
  height: 28px;
  flex: none;
  align-items: center;
  gap: 4px;
  border: 1px solid var(--th-line);
  border-radius: 8px;
  padding: 0 9px;
  background: var(--th-panel);
  color: var(--th-muted);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
  transition:
    color 150ms ease,
    border-color 150ms ease,
    background-color 150ms ease;
}

.ledger-reset:hover:not(:disabled) {
  border-color: color-mix(in srgb, rgb(var(--primary-color)) 28%, var(--th-line));
  background: color-mix(in srgb, rgb(var(--primary-color)) 4%, var(--th-panel));
  color: rgb(var(--primary-color));
}

.ledger-reset:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.ledger-reset svg {
  font-size: 13px;
}

.ledger-filters__secondary {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}

.ledger-chip-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.ledger-filter-chip {
  display: inline-flex;
  height: 23px;
  align-items: center;
  gap: 5px;
  border: 1px solid transparent;
  border-radius: 999px;
  padding: 0 8px;
  background: color-mix(in srgb, var(--th-sunken) 70%, var(--th-panel));
  color: var(--th-muted);
  font: inherit;
  font-size: 10.5px;
  line-height: 1;
  cursor: pointer;
  transition:
    color 150ms ease,
    border-color 150ms ease,
    background-color 150ms ease;
}

.ledger-filter-chip i {
  width: 5px;
  height: 5px;
  flex: none;
  border-radius: 50%;
  opacity: 0.62;
}

.ledger-filter-chip:hover {
  border-color: var(--th-line);
  background: var(--th-panel);
  color: var(--th-ink-soft);
}

.ledger-filter-chip.is-active {
  border-color: color-mix(in srgb, rgb(var(--primary-color)) 22%, var(--th-line));
  background: color-mix(in srgb, rgb(var(--primary-color)) 7%, var(--th-panel));
  color: var(--th-ink-soft);
  font-weight: 600;
}

.ledger-filter-chip.is-active i {
  opacity: 1;
}

.ledger-filter-chip--priority {
  min-width: 36px;
  justify-content: center;
}

.ledger-filters__divider {
  width: 1px;
  height: 14px;
  background: var(--th-line);
}

.ledger-filters__range {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 9px;
  border-top: 1px dashed var(--th-line);
  padding-top: 8px;
  color: var(--th-muted);
  font-size: 10.5px;
}

.ledger-filters__range-label {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--th-warn);
  font-weight: 600;
}

.ledger-filters__range-label svg {
  font-size: 12px;
}

@media (max-width: 760px) {
  .ledger-filters {
    padding: 11px 12px;
  }

  .ledger-search {
    min-width: 100%;
  }

  .ledger-filter-field {
    min-width: 0;
    flex: 1;
    width: auto !important;
  }

  .ledger-reset {
    width: 100%;
    justify-content: center;
  }

  .ledger-filters__divider {
    display: none;
  }
}
</style>
