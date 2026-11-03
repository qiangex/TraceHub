<script setup lang="ts">
import { WORKLOG_PERIOD_OPTIONS } from './period-options';
import type { WorklogPeriodMode } from './period-options';

defineOptions({
  name: 'WorklogFilterBar'
});

defineProps<{
  projectOptions: Array<{ label: string; value: number }>;
  userOptions: Array<{ label: string; value: number }>;
  canReset: boolean;
  canReport: boolean;
  canExport: boolean;
  selectedCount: number;
  deleting: boolean;
}>();

const emit = defineEmits<{
  reset: [];
  report: [];
  export: [];
  create: [];
  delete: [];
}>();

const periodMode = defineModel<WorklogPeriodMode>('periodMode', { required: true });
const dateRange = defineModel<[string, string] | null>('dateRange', { required: true });
const projectId = defineModel<number | null>('projectId', { required: true });
const userId = defineModel<number | null>('userId', { required: true });
const kind = defineModel<Api.Worklog.Kind | null>('kind', { required: true });
const relation = defineModel<'linked' | 'unlinked' | null>('relation', { required: true });

const kindOptions: Array<{ label: string; value: Api.Worklog.Kind }> = [
  { label: '实际报工', value: 'actual' },
  { label: '事后调整', value: 'adjust' }
];

const relationOptions: Array<{ label: string; value: 'linked' | 'unlinked' }> = [
  { label: '已关联', value: 'linked' },
  { label: '未关联', value: 'unlinked' }
];
</script>

<template>
  <div class="flex shrink-0 flex-wrap items-center gap-8px border-y border-line px-16px py-12px max-sm:px-12px">
    <div class="flex min-w-0 flex-1 flex-wrap items-center gap-8px">
      <NSelect
        v-model:value="periodMode"
        class="w-116px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="WORKLOG_PERIOD_OPTIONS"
        aria-label="时间范围"
      />
      <NDatePicker
        v-if="periodMode === 'custom'"
        v-model:formatted-value="dateRange"
        class="w-250px max-sm:w-full"
        size="small"
        type="daterange"
        value-format="yyyy-MM-dd"
        :clearable="false"
        aria-label="自定义日期范围"
      />
      <NSelect
        v-model:value="projectId"
        class="w-160px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="projectOptions"
        placeholder="全部项目"
        clearable
        filterable
        aria-label="项目"
      />
      <NSelect
        v-model:value="userId"
        class="w-132px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="userOptions"
        placeholder="全部成员"
        clearable
        filterable
        aria-label="成员"
      />
      <NSelect
        v-model:value="kind"
        class="w-120px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="kindOptions"
        placeholder="全部类别"
        clearable
        aria-label="报工类别"
      />
      <NSelect
        v-model:value="relation"
        class="w-112px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="relationOptions"
        placeholder="全部关联"
        clearable
        aria-label="关联状态"
      />
      <NButton size="small" secondary type="warning" :disabled="!canReset" @click="emit('reset')">
        <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
        重置
      </NButton>
    </div>

    <div class="ml-auto flex items-center gap-8px max-sm:ml-0 max-sm:grid max-sm:w-full max-sm:grid-cols-2">
      <NButton size="small" type="primary" class="max-sm:w-full" @click="emit('create')">
        <template #icon><SvgIcon icon="mdi:plus" /></template>
        记一笔工时
      </NButton>
      <NButton
        size="small"
        secondary
        type="error"
        class="max-sm:w-full"
        :disabled="!selectedCount"
        :loading="deleting"
        :title="selectedCount ? `删除勾选的 ${selectedCount} 笔报工` : '先勾选要删除的报工'"
        @click="emit('delete')"
      >
        <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
        删除{{ selectedCount ? ` ${selectedCount}` : '' }}
      </NButton>
      <NButton
        size="small"
        secondary
        type="success"
        class="max-sm:w-full"
        :disabled="!canExport"
        @click="emit('export')"
      >
        <template #icon><SvgIcon icon="mdi:file-excel-outline" /></template>
        导出表格
      </NButton>
      <NButton
        size="small"
        secondary
        type="info"
        class="max-sm:w-full"
        :disabled="!canReport"
        :title="selectedCount ? `只上报勾选的 ${selectedCount} 笔报工` : '按当前筛选条件上报全部报工'"
        @click="emit('report')"
      >
        <template #icon><SvgIcon icon="mdi:clipboard-text-outline" /></template>
        上报名单{{ selectedCount ? ` ${selectedCount}` : '' }}
      </NButton>
    </div>
  </div>
</template>

<style scoped></style>
