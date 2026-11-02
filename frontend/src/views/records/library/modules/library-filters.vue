<script setup lang="ts">
import { LIBRARY_CATEGORY_OPTIONS } from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';
import type { LibraryFilterState } from './library-filter';

defineOptions({ name: 'LibraryFilters' });

const props = defineProps<{
  filters: LibraryFilterState;
  canReset: boolean;
}>();

const emit = defineEmits<{
  patch: [patch: Partial<LibraryFilterState>];
  reset: [];
}>();

const metaStore = useMetaStore();
</script>

<template>
  <div class="grid grid-cols-2 items-end gap-x-12px gap-y-10px border-b border-line px-16px py-12px lg:flex lg:flex-wrap">
    <div class="col-span-2 min-w-0 lg:min-w-300px lg:flex-1">
      <span class="field-label">关键词</span>
      <NInput
        :value="props.filters.keyword"
        clearable
        size="small"
        placeholder="搜索资料标题、说明或历史文件名"
        @update:value="value => emit('patch', { keyword: value })"
      >
        <template #prefix><SvgIcon icon="mdi:magnify" /></template>
      </NInput>
    </div>

    <div class="flex min-w-0 flex-col gap-5px lg:w-160px">
      <span class="field-label">所属项目</span>
      <NSelect
        :value="props.filters.project_id"
        clearable
        filterable
        size="small"
        :options="metaStore.projectOptions"
        placeholder="全部项目"
        @update:value="value => emit('patch', { project_id: value })"
      />
    </div>

    <div class="flex min-w-0 flex-col gap-5px lg:w-150px">
      <span class="field-label">资料类型</span>
      <NSelect
        :value="props.filters.category"
        clearable
        size="small"
        :options="LIBRARY_CATEGORY_OPTIONS"
        placeholder="全部类型"
        @update:value="value => emit('patch', { category: value })"
      />
    </div>

    <NButton
      class="col-span-2 justify-self-start lg:ml-auto"
      size="small"
      secondary
      :disabled="!props.canReset"
      @click="emit('reset')"
    >
      <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
      重置筛选
    </NButton>
  </div>
</template>
