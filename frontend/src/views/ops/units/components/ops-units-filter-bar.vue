<script setup lang="ts">
defineOptions({
  name: 'OpsUnitsFilterBar'
});

/** 运维档案查询条：筛选变化由页面统一防抖后查询。 */
const props = defineProps<{
  filters: Api.Ops.UnitFilters;
  canReset: boolean;
}>();

const emit = defineEmits<{
  patch: [patch: Partial<Api.Ops.UnitFilters>];
  reset: [];
}>();

const lockOptions = [
  { label: '已锁定', value: 'locked' },
  { label: '未锁定', value: 'unlocked' }
];
</script>

<template>
  <div class="ops-filter-bar">
    <div class="ops-filter-search">
      <span class="ops-filter-search__icon"><SvgIcon icon="mdi:magnify" /></span>
      <NInput
        :value="props.filters.keyword"
        size="small"
        clearable
        placeholder="单位编码、名称、简称或联系人"
        aria-label="搜索运维单位"
        @update:value="value => emit('patch', { keyword: value })"
      />
    </div>

    <NSelect
      :value="props.filters.locked == null ? null : props.filters.locked ? 'locked' : 'unlocked'"
      class="ops-filter-field ops-filter-field--short"
      size="small"
      :options="lockOptions"
      clearable
      placeholder="锁定状态"
      aria-label="锁定状态"
      @update:value="value => emit('patch', { locked: value == null ? null : value === 'locked' })"
    />
    <button
      type="button"
      class="ops-filter-reset"
      :disabled="!props.canReset"
      aria-label="重置筛选"
      @click="emit('reset')"
    >
      <SvgIcon icon="mdi:backup-restore" />
      重置
    </button>

    <div class="ml-auto flex flex-wrap items-center gap-8px">
      <slot name="actions" />
    </div>
  </div>
</template>
