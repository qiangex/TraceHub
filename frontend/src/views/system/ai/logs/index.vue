<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue';
import dayjs from 'dayjs';
import type { FlatResponseData } from '@sa/axios';
import { fetchAiCallLogOptions, fetchAiCallLogs, fetchAiCallLogSummary } from '@/service/api';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { useAppStore } from '@/store/modules/app';
import { formatLatencySeconds } from '@/utils/common';
import { createCallLogColumns } from '../modules/table-columns';
import CallLogDetailDrawer from './modules/call-log-detail-drawer.vue';

type CallLogResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Ai.CallLog>>;

/**
 * AI 能力 → 调用记录。
 *
 * 固定展示业务调用；测试连接与模型刷新不再作为页面检索条件。
 */
const BUSINESS_CALL_TYPE = 'business' as const;
const filters = reactive({
  provider_id: null as number | null,
  model: null as string | null,
  success: 'all' as 'all' | 'success' | 'failure'
});
const dateRange = ref<[number, number] | null>(null);
const summary = ref<Api.Ai.CallLogSummary | null>(null);
const options = ref<Api.Ai.CallLogOptions>({ providers: [], models: [], scenes: [] });
const detailVisible = ref(false);
const activeLog = ref<Api.Ai.CallLog | null>(null);
const showCostColumn = ref(false);
const appStore = useAppStore();
const tableThemeOverrides = { borderColor: 'var(--th-line)' };
let summaryRequestSequence = 0;
let tableRequestSequence = 0;

const providerOptions = computed(() => options.value.providers);
const modelOptions = computed(() => options.value.models.map(model => ({ label: model, value: model })));
const successOptions = [
  { label: '全部结果', value: 'all' },
  { label: '成功', value: 'success' },
  { label: '失败', value: 'failure' }
];
const canReset = computed(
  () =>
    filters.provider_id != null ||
    filters.model != null ||
    filters.success !== 'all' ||
    dateRange.value != null
);
const queryKey = computed(() =>
  JSON.stringify({
    provider_id: filters.provider_id,
    model: filters.model,
    success: filters.success,
    start_date: dateRange.value?.[0] ?? null,
    end_date: dateRange.value?.[1] ?? null
  })
);

const { columns, data, loading, pagination, mobilePagination, getDataByPage, reloadColumns } =
  useNaivePaginatedTable<CallLogResponse, Api.Ai.CallLog>({
    api: fetchLogs,
    transform: pageResultTransform,
    immediate: false,
    columns: () =>
      createCallLogColumns({
        rowNumberOf,
        fixedActions: !appStore.isMobile,
        showCost: showCostColumn.value,
        onView: openDetail
      }),
    paginationProps: { pageSizes: [10, 20, 50, 100] }
  });

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;
  return (page - 1) * pageSize + rowIndex + 1;
}

async function fetchLogs(): Promise<CallLogResponse> {
  const sequence = ++tableRequestSequence;
  const response = await fetchAiCallLogs(buildQuery());

  if (sequence !== tableRequestSequence) return response;

  const showCost =
    response.data?.items.some(row => row.cost_amount != null && row.cost_amount !== '') ?? false;
  if (showCostColumn.value !== showCost) {
    showCostColumn.value = showCost;
    reloadColumns();
  }
  return response;
}

function openDetail(row: Api.Ai.CallLog) {
  activeLog.value = row;
  detailVisible.value = true;
}

function buildQuery(includePaging = true): Api.Ai.CallLogFilters {
  return {
    provider_id: filters.provider_id,
    model: filters.model,
    success: filters.success === 'all' ? null : filters.success === 'success',
    call_type: BUSINESS_CALL_TYPE,
    start_date: dateRange.value ? dayjs(dateRange.value[0]).format('YYYY-MM-DD') : null,
    end_date: dateRange.value ? dayjs(dateRange.value[1]).format('YYYY-MM-DD') : null,
    ...(includePaging ? { page: pagination.page, pageSize: pagination.pageSize } : {})
  };
}

async function loadSummary() {
  const sequence = ++summaryRequestSequence;
  const { data: summaryData } = await fetchAiCallLogSummary(buildQuery(false));

  if (sequence !== summaryRequestSequence) return;

  summary.value = summaryData;
}

async function loadOptions() {
  const { data: optionData } = await fetchAiCallLogOptions();
  options.value = optionData ?? { providers: [], models: [], scenes: [] };
}

async function reload() {
  await Promise.all([loadSummary(), getDataByPage(1)]);
}

function resetFilters() {
  filters.provider_id = null;
  filters.model = null;
  filters.success = 'all';
  dateRange.value = null;
}

let searchTimer: number | undefined;

watch(queryKey, () => {
  window.clearTimeout(searchTimer);
  searchTimer = window.setTimeout(() => {
    void reload();
  }, 300);
});

onUnmounted(() => {
  window.clearTimeout(searchTimer);
});

onMounted(async () => {
  await loadOptions();
  await reload();
});
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <section class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="grid shrink-0 grid-cols-2 gap-px border-b border-line bg-line lg:grid-cols-5">
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-primary-soft text-18px text-primary">
            <SvgIcon icon="mdi:counter" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ink">{{ summary?.calls ?? 0 }}</strong>
            <span class="block text-11px text-muted">调用次数</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-ok-soft text-18px text-ok">
            <SvgIcon icon="mdi:check-decagram-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ok">{{ summary?.success_rate ?? 0 }}%</strong>
            <span class="block text-11px text-muted">成功率</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-primary-soft text-18px text-primary">
            <SvgIcon icon="mdi:chart-donut" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ink">
              {{ (summary?.total_tokens ?? 0).toLocaleString('zh-CN') }}
            </strong>
            <span class="block text-11px text-muted">Token 总量</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-warn-soft text-18px text-warn">
            <SvgIcon icon="mdi:timer-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ink">
              {{ formatLatencySeconds(summary?.avg_latency_ms) }}
            </strong>
            <span class="block text-11px text-muted">平均耗时</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-danger-soft text-18px text-danger">
            <SvgIcon icon="mdi:alert-circle-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ink">
              {{ summary?.failures ?? 0 }} / {{ summary?.fallback_switches ?? 0 }}
            </strong>
            <span class="block text-11px text-muted">失败 / 备用切换</span>
          </div>
        </div>
      </div>

      <div class="shrink-0 border-b border-line px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-end gap-10px">
          <div class="min-w-210px flex-[1.4]">
            <label class="field-label">调用日期</label>
            <NDatePicker v-model:value="dateRange" type="daterange" size="small" clearable class="w-full" />
          </div>
          <div class="min-w-140px flex-1">
            <label class="field-label">模型服务</label>
            <NSelect
              v-model:value="filters.provider_id"
              :options="providerOptions"
              size="small"
              clearable
              filterable
              placeholder="全部服务"
            />
          </div>
          <div class="min-w-140px flex-1">
            <label class="field-label">模型</label>
            <NSelect
              v-model:value="filters.model"
              :options="modelOptions"
              size="small"
              clearable
              filterable
              placeholder="全部模型"
            />
          </div>
          <div class="min-w-110px flex-1">
            <label class="field-label">结果</label>
            <NSelect v-model:value="filters.success" :options="successOptions" size="small" />
          </div>
          <NButton class="sm:ml-auto" size="small" secondary :disabled="!canReset" @click="resetFilters">
            <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
            重置筛选
          </NButton>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            remote
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :columns="columns"
            :data="data"
            :loading="loading"
            :row-key="row => row.id"
            :scroll-x="scrollX"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">
                {{ canReset ? '没有匹配的调用记录' : '还没有模型调用' }}
              </p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <span class="text-12px text-muted">共 {{ pagination.itemCount }} 条调用</span>
          <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </section>

    <CallLogDetailDrawer v-model:visible="detailVisible" :log="activeLog" />
  </div>
</template>

<style scoped></style>
