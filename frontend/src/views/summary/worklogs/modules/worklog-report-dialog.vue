<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import dayjs from 'dayjs';
import { fetchWorklogReport } from '@/service/api';
import { copyText } from '@/utils/common';

defineOptions({
  name: 'WorklogReportDialog'
});

const props = defineProps<{
  filters: Api.Worklog.ReportFilters;
}>();

const visible = defineModel<boolean>('visible', { required: true });

const loading = ref(false);
const report = ref<Api.Worklog.Report | null>(null);
let requestSequence = 0;

const periodLabel = computed(() => {
  if (report.value?.start && report.value?.end) {
    return `${dayjs(report.value.start).format('YYYY 年 M 月 D 日')} - ${dayjs(report.value.end).format('YYYY 年 M 月 D 日')}`;
  }

  return '全部时间';
});
const selectionCount = computed(() => props.filters.ids?.length ?? 0);

async function load() {
  const sequence = ++requestSequence;
  loading.value = true;
  report.value = null;

  try {
    const { data, error } = await fetchWorklogReport(props.filters);

    if (error || sequence !== requestSequence) return;

    report.value = data ?? null;
  } finally {
    if (sequence === requestSequence) loading.value = false;
  }
}

async function copyReport() {
  if (!report.value) return;

  if (await copyText(report.value.text)) {
    window.$message?.success('已复制上报名单');
    return;
  }

  window.$message?.error('复制失败，浏览器没有授予剪贴板权限');
}

watch(
  [visible, () => props.filters],
  ([isVisible]) => {
    if (isVisible) void load();
  },
  { immediate: true }
);
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    title="上报名单"
    style="width: min(720px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NSpin :show="loading">
      <div v-if="report" class="flex flex-col gap-12px">
        <div class="flex flex-wrap items-center gap-x-14px gap-y-6px rd-9px bg-sunken px-12px py-9px">
          <span class="text-12px text-muted">{{ periodLabel }}</span>
          <span v-if="selectionCount" class="text-12px text-primary">已选 {{ selectionCount }} 笔报工</span>
          <span class="text-12px text-muted">共 {{ report.groups.length }} 位成员</span>
          <span class="text-12px text-muted">{{ report.total_items }} 个工作项</span>
          <strong class="ml-auto text-13px tabular-nums text-ink">{{ report.total_days }} 人天</strong>
        </div>

        <div
          class="max-h-[min(58vh,520px)] min-h-220px overflow-auto rd-9px border border-line px-14px py-12px"
        >
          <MarkdownBlock :source="report.text" />
        </div>
      </div>

      <div v-else class="grid min-h-220px place-items-center">
        <p class="m-0 text-12px text-muted">{{ loading ? '正在生成上报名单' : '暂无可上报的工时' }}</p>
      </div>
    </NSpin>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton secondary type="info" @click="visible = false">关闭</NButton>
        <NButton type="primary" :disabled="!report" @click="copyReport">
          <template #icon><SvgIcon icon="mdi:content-copy" /></template>
          复制正文
        </NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
