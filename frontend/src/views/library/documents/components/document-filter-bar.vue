<script setup lang="ts">
import { LIBRARY_CATEGORY_OPTIONS } from '@/constants/library';
import { useMetaStore } from '@/store/modules/meta';
import type { DocumentFilterState } from '../modules/document-filter';

defineOptions({ name: 'DocumentFilterBar' });

const props = defineProps<{
  filters: DocumentFilterState;
  canReset: boolean;
}>();

const emit = defineEmits<{
  patch: [patch: Partial<DocumentFilterState>];
  reset: [];
}>();

const metaStore = useMetaStore();
</script>

<template>
  <div class="grid grid-cols-2 items-end gap-x-12px gap-y-10px border-b border-line px-16px py-12px lg:flex lg:flex-wrap">
    <div class="col-span-2 min-w-0 lg:w-300px lg:shrink-0">
      <NInput
        :value="props.filters.keyword"
        clearable
        size="small"
        placeholder="搜索资料标题、说明或历史文件名"
        aria-label="关键词"
        @update:value="value => emit('patch', { keyword: value })"
      >
        <template #prefix><SvgIcon icon="mdi:magnify" /></template>
      </NInput>
    </div>

    <div class="min-w-0 lg:w-160px">
      <NSelect
        :value="props.filters.project_id"
        clearable
        filterable
        size="small"
        :options="metaStore.projectOptions"
        placeholder="全部项目"
        aria-label="所属项目"
        @update:value="value => emit('patch', { project_id: value })"
      />
    </div>

    <div class="min-w-0 lg:w-150px">
      <NSelect
        :value="props.filters.category"
        clearable
        size="small"
        :options="LIBRARY_CATEGORY_OPTIONS"
        placeholder="全部类型"
        aria-label="资料类型"
        @update:value="value => emit('patch', { category: value })"
      />
    </div>

    <NButton
      class="col-span-2 justify-self-start"
      size="small"
      secondary
      :disabled="!props.canReset"
      @click="emit('reset')"
    >
      <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
      重置筛选
    </NButton>

    <div class="col-span-2 flex flex-wrap items-center justify-self-end gap-8px lg:ml-auto">
      <slot name="actions" />
    </div>
  </div>
</template>
