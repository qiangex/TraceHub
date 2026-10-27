<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import dayjs from 'dayjs';
import { useLoading } from '@sa/hooks';
import { copyText } from '@/utils/common';
import { fetchWeeklyReport } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

/**
 * 周报汇总：把一段时间内的新增 / 完成 / 超期汇成一份草稿。
 *
 * 左侧选范围，右侧看正文与明细；明细的"查看全部"把同一段时间范围带到记录台账，两边口径必然一致。
 */
const RANGES = [
  { label: '近 7 天', days: 7, hint: '一周例会常用' },
  { label: '近 14 天', days: 14, hint: '两周一轮的节奏' },
  { label: '近 30 天', days: 30, hint: '月末复盘' }
];

/** 每个分组的说明文案，以及"查看全部"要带给台账的时间条件。 */
const SECTION_META: Record<string, { hint: string; query?: (from: string, to: string) => Record<string, string> }> = {
  新增: { hint: '本周期提出', query: (from, to) => ({ created_after: from, created_before: to }) },
  已完成: { hint: '本周期完成', query: (from, to) => ({ completed_after: from, completed_before: to }) },
  代码活动: { hint: '本周期 SVN 提交' },
  超期中: { hint: '当前仍然超期', query: () => ({ overdue_only: '1' }) }
};

const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const days = ref(7);
const projectId = ref<number | null>(null);
const report = ref<Api.Ai.WeeklyReport | null>(null);

const startDate = computed(() =>
  dayjs()
    .subtract(days.value - 1, 'day')
    .format('YYYY-MM-DD')
);
const endDate = computed(() => dayjs().format('YYYY-MM-DD'));

const metrics = computed(() => [
  { label: '新增', value: report.value?.stats.created ?? 0, tone: 'primary' as const },
  { label: '已完成', value: report.value?.stats.completed ?? 0, tone: 'ok' as const },
  { label: '未闭环', value: report.value?.stats.open ?? 0, tone: 'primary' as const },
  { label: '其中超期', value: report.value?.stats.overdue ?? 0, tone: 'danger' as const }
]);

const developmentMetrics = computed(() => [
  { label: 'SVN 提交', value: report.value?.development?.revisions ?? 0, tone: 'primary' as const },
  { label: '代码活动成员', value: report.value?.development?.active_users ?? 0, tone: 'ok' as const },
  { label: '报工人天', value: report.value?.development?.worklog_days ?? 0, tone: 'primary' as const },
  { label: '提交关联记录', value: report.value?.development?.linked_items ?? 0, tone: 'ok' as const }
]);

const sectionViews = computed(() =>
  Object.entries(report.value?.sections ?? {}).map(([title, lines]) => {
    const config = SECTION_META[title];

    return {
      title,
      lines,
      hint: config?.hint ?? '',
      query: config?.query?.(startDate.value, endDate.value) ?? {},
      linkable: Boolean(config?.query)
    };
  })
);

const sourceLabel = computed(() => {
  const generator = report.value?.source === 'llm' ? '大模型生成' : '内置规则生成';
  const sources = report.value?.sources?.length ? report.value.sources.join(' + ') : '台账';

  return `${generator} · 数据来源：${sources}`;
});

async function load() {
  startLoading();
  try {
    const { data } = await fetchWeeklyReport(days.value, projectId.value);
    report.value = data;
  } finally {
    endLoading();
  }
}

async function copyReport() {
  if (!report.value) return;

  if (await copyText(report.value.text)) {
    window.$message?.success('已复制汇总正文');
    return;
  }

  window.$message?.error('复制失败，浏览器没有授予剪贴板权限');
}

watch([days, projectId], load);

onMounted(() => {
  metaStore.load();
  load();
});
</script>

<template>
  <div class="flex flex-col">
    <PageHeader>
      <template #left>
        <span class="text-12px text-muted">{{ startDate }} ~ {{ endDate }}</span>
      </template>
      <template #actions>
        <NButton :disabled="!report" @click="copyReport">
          <template #icon><SvgIcon icon="mdi:content-copy" /></template>
          复制文本
        </NButton>
        <NButton type="primary" :loading="loading" @click="load">
          <template #icon><SvgIcon icon="mdi:refresh" /></template>
          重新生成
        </NButton>
      </template>
    </PageHeader>

    <div class="flex flex-col gap-16px lg:flex-row lg:items-start lg:gap-20px">
      <aside class="card-pad w-full shrink-0 lg:w-212px">
        <label class="field-label">时间范围</label>
        <nav class="grid grid-cols-3 gap-4px lg:flex lg:flex-col">
          <button
            v-for="range in RANGES"
            :key="range.days"
            type="button"
            class="cursor-pointer rd-8px px-12px py-8px text-left text-13px transition-colors"
            :class="
              days === range.days
                ? 'bg-primary-50 font-500 text-primary'
                : 'text-ink-soft hover:bg-sunken hover:text-ink'
            "
            @click="days = range.days"
          >
            {{ range.label }}
            <span class="mt-2px block text-11px font-normal text-muted">{{ range.hint }}</span>
          </button>
        </nav>

        <div class="my-16px h-1px bg-line" />

        <label class="field-label">项目</label>
        <NSelect
          v-model:value="projectId"
          class="w-full"
          :options="metaStore.projectOptions"
          placeholder="全部项目"
          clearable
        />

        <p class="mt-16px mb-0 text-11px leading-relaxed text-muted">
          汇总只出草稿，发出去之前自己过一遍。数据范围 {{ startDate }} ~ {{ endDate }}。
        </p>
      </aside>

      <div class="min-w-0 flex flex-1 flex-col gap-16px">
        <div class="grid grid-cols-2 gap-16px lg:grid-cols-4">
          <MetricCard v-for="metric in metrics" :key="metric.label" v-bind="metric" />
        </div>

        <div v-if="report" class="grid grid-cols-2 gap-16px lg:grid-cols-4">
          <MetricCard v-for="metric in developmentMetrics" :key="metric.label" v-bind="metric" />
        </div>

        <NSpin :show="loading">
          <section class="card">
            <header class="flex flex-wrap items-baseline gap-10px border-b border-line px-20px py-14px">
              <h3 class="m-0 text-15px font-600 text-ink">汇总正文</h3>
              <span class="text-12px text-muted">{{ sourceLabel }}</span>
              <span class="ml-auto text-12px tabular-nums text-muted">{{ startDate }} ~ {{ endDate }}</span>
            </header>
            <div class="max-h-480px overflow-y-auto px-20px py-16px">
              <MarkdownBlock v-if="report" :source="report.text" />
            </div>
          </section>

          <div class="mt-16px grid gap-16px lg:grid-cols-3">
            <section v-for="section in sectionViews" :key="section.title" class="card overflow-hidden">
              <header class="flex items-baseline gap-10px border-b border-line px-20px py-14px">
                <h3 class="m-0 text-15px font-600 text-ink">{{ section.title }}</h3>
                <span class="text-12px tabular-nums text-muted">{{ section.lines.length }}</span>
                <span class="text-12px text-muted">{{ section.hint }}</span>
              </header>

              <p v-if="!section.lines.length" class="m-0 py-16px text-center text-12px text-muted">无</p>
              <ol v-else class="m-0 max-h-260px list-none overflow-y-auto px-20px py-14px">
                <li
                  v-for="(line, index) in section.lines"
                  :key="index"
                  class="border-b border-line py-6px text-13px leading-relaxed text-ink-soft last:border-b-0"
                >
                  {{ line }}
                </li>
              </ol>

              <footer v-if="section.lines.length && section.linkable" class="border-t border-line px-20px py-10px">
                <RouterLink class="text-12px" :to="{ name: 'records_ledger', query: section.query }">
                  查看全部
                </RouterLink>
              </footer>
            </section>
          </div>
        </NSpin>
      </div>
    </div>
  </div>
</template>

<style scoped></style>
