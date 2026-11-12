<script setup lang="ts">
import { WORKLOG_PERIOD_OPTIONS } from '../modules/period-options';
import type { WorklogPeriodMode } from '../modules/period-options';

defineOptions({
  name: 'WorklogFilterBar'
});

defineProps<{
  projectOptions: Array<{ label: string; value: number }>;
  userOptions: Array<{ label: string; value: number }>;
  canReset: boolean;
}>();

const emit = defineEmits<{ reset: [] }>();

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
  { label: '已关联记录', value: 'linked' },
  { label: '未关联记录', value: 'unlinked' }
];
</script>

<template>
  <div class="worklog-filters">
    <div class="worklog-filters__fields">
      <div class="worklog-filter-field worklog-filter-field--period">
        <NSelect
          v-model:value="periodMode"
          size="small"
          :options="WORKLOG_PERIOD_OPTIONS"
          aria-label="时间范围"
        />
      </div>

      <div v-if="periodMode === 'custom'" class="worklog-filter-field worklog-filter-field--range">
        <NDatePicker
          v-model:formatted-value="dateRange"
          size="small"
          type="daterange"
          value-format="yyyy-MM-dd"
          :clearable="false"
          aria-label="自定义区间"
        />
      </div>

      <div class="worklog-filter-field worklog-filter-field--project">
        <NSelect
          v-model:value="projectId"
          size="small"
          :options="projectOptions"
          placeholder="全部项目"
          aria-label="项目"
          clearable
          filterable
        />
      </div>

      <div class="worklog-filter-field worklog-filter-field--user">
        <NSelect
          v-model:value="userId"
          size="small"
          :options="userOptions"
          placeholder="全部成员"
          aria-label="成员"
          clearable
          filterable
        />
      </div>

      <div class="worklog-filter-field worklog-filter-field--kind">
        <NSelect
          v-model:value="kind"
          size="small"
          :options="kindOptions"
          placeholder="全部类别"
          aria-label="报工类别"
          clearable
        />
      </div>

      <div class="worklog-filter-field worklog-filter-field--relation">
        <NSelect
          v-model:value="relation"
          size="small"
          :options="relationOptions"
          placeholder="全部关联"
          aria-label="关联状态"
          clearable
        />
      </div>

      <button type="button" class="worklog-reset" :disabled="!canReset" @click="emit('reset')">
        <SvgIcon icon="mdi:backup-restore" />
        重置
      </button>

      <div class="ml-auto flex flex-wrap items-center gap-6px">
        <slot name="actions" />
      </div>
    </div>
  </div>
</template>

