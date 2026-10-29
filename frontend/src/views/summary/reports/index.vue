<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import dayjs from 'dayjs';
import { useLoading } from '@sa/hooks';
import { copyText } from '@/utils/common';
import { fetchWeeklyReport } from '@/service/api';
import { useMetaStore } from '@/store/modules/meta';

/**
 * 周报汇总：把一段时间内的新增、完成、风险与开发活动整理成一份周期简报。
 *
 * 页面刻意不使用卡片堆叠，正文是一张连续的编辑纸面；筛选、数字和底稿都作为版面的一部分。
 */
const RANGES = [
  { label: '近 7 天', days: 7, hint: '一周例会常用' },
  { label: '近 14 天', days: 14, hint: '双周节奏' },
  { label: '近 30 天', days: 30, hint: '月末复盘' }
];

const SECTION_META: Record<
  string,
  {
    hint: string;
    icon: string;
    tone: 'created' | 'completed' | 'development' | 'overdue';
    query?: (from: string, to: string) => Record<string, string>;
  }
> = {
  新增: {
    hint: '本周期提出',
    icon: 'mdi:plus-circle-outline',
    tone: 'created',
    query: (from, to) => ({ created_after: from, created_before: to })
  },
  已完成: {
    hint: '本周期完成',
    icon: 'mdi:check-circle-outline',
    tone: 'completed',
    query: (from, to) => ({ completed_after: from, completed_before: to })
  },
  代码活动: { hint: '本周期 SVN 提交', icon: 'mdi:source-repository', tone: 'development' },
  超期中: {
    hint: '当前仍然超期',
    icon: 'mdi:alert-circle-outline',
    tone: 'overdue',
    query: () => ({ overdue_only: '1' })
  }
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
const dateRange = computed(() => `${startDate.value.replaceAll('-', '.')} — ${endDate.value.replaceAll('-', '.')}`);
const activeRange = computed(() => RANGES.find(range => range.days === days.value) ?? RANGES[0]);
const projectLabel = computed(
  () => metaStore.projectOptions.find(option => option.value === projectId.value)?.label ?? '全部项目'
);
const reportModeLabel = computed(() => (report.value?.source === 'llm' ? '大模型润色' : '规则汇总'));
const dataSourcesLabel = computed(() => {
  const sources = report.value?.sources?.length ? report.value.sources.join(' + ') : '台账';

  return `${reportModeLabel.value} · ${sources}`;
});
const issueCode = computed(() => `R${String(days.value).padStart(2, '0')}`);
const overdueShare = computed(() => {
  const open = report.value?.stats.open ?? 0;

  return open ? Math.round(((report.value?.stats.overdue ?? 0) / open) * 100) : 0;
});

const stats = computed(() => [
  {
    key: 'created',
    label: '新增记录',
    note: '本周期进入',
    value: report.value?.stats.created ?? 0
  },
  {
    key: 'completed',
    label: '完成记录',
    note: '本周期关闭',
    value: report.value?.stats.completed ?? 0
  },
  {
    key: 'open',
    label: '未闭环',
    note: '当前仍打开',
    value: report.value?.stats.open ?? 0
  },
  {
    key: 'overdue',
    label: '超期项',
    note: `占未闭环 ${overdueShare.value}%`,
    value: report.value?.stats.overdue ?? 0
  }
]);

const development = computed(() => report.value?.development ?? null);
const diffTotal = computed(() => Math.max((development.value?.added_lines ?? 0) + (development.value?.deleted_lines ?? 0), 1));
const addedWidth = computed(() => `${((development.value?.added_lines ?? 0) / diffTotal.value) * 100}%`);
const deletedWidth = computed(() => `${((development.value?.deleted_lines ?? 0) / diffTotal.value) * 100}%`);

const sectionViews = computed(() =>
  Object.entries(report.value?.sections ?? {}).map(([title, lines], index) => {
    const config = SECTION_META[title];

    return {
      title,
      lines,
      index: String(index + 1).padStart(2, '0'),
      hint: config?.hint ?? '',
      icon: config?.icon ?? 'mdi:circle-outline',
      tone: config?.tone ?? 'created',
      query: config?.query?.(startDate.value, endDate.value) ?? {},
      linkable: Boolean(config?.query)
    };
  })
);

function formatNumber(value?: number | null) {
  return Number(value ?? 0).toLocaleString('zh-CN', { maximumFractionDigits: 1 });
}

async function load() {
  startLoading();
  try {
    const { data, error } = await fetchWeeklyReport(days.value, projectId.value);
    if (error) return;

    report.value = data ?? null;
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

watch([days, projectId], () => {
  report.value = null;
});

onMounted(() => {
  metaStore.load();
});
</script>

<template>
  <div class="report-page flex min-w-0 flex-col">
    <NSpin :show="loading">
      <article class="report-sheet">
        <header class="report-masthead">
          <div class="report-masthead__top">
            <div class="report-identity">
              <span class="report-kicker">TRACEHUB / WEEKLY FIELD REPORT</span>
              <h1>周期工作简报<span class="report-title-mark">。</span></h1>
              <p>把台账进展、工时投入与代码活动整理成一份可核对的周期记录。</p>
            </div>

            <div class="report-masthead__meta">
              <div class="report-issue" aria-label="本期编号与日期">
                <span class="report-issue__label">ISSUE</span>
                <strong>{{ issueCode }}</strong>
                <span>{{ dateRange }}</span>
              </div>

              <div class="report-actions" aria-label="简报操作">
                <button type="button" class="report-action" :disabled="!report" @click="copyReport">
                  <SvgIcon icon="mdi:content-copy" />
                  复制正文
                </button>
                <button
                  type="button"
                  class="report-action report-action--primary"
                  :class="{ 'report-action--loading': loading }"
                  :disabled="loading"
                  :aria-busy="loading"
                  @click="load"
                >
                  <SvgIcon
                    :icon="loading ? 'mdi:loading' : report ? 'mdi:refresh' : 'mdi:play-circle-outline'"
                  />
                  {{ loading ? '生成中' : report ? '重新生成' : '生成周报' }}
                </button>
              </div>
            </div>
          </div>

          <div class="report-statline">
            <div v-for="stat in stats" :key="stat.key" class="report-stat" :class="`report-stat--${stat.key}`">
              <div class="report-stat__value">{{ formatNumber(stat.value) }}</div>
              <div class="report-stat__copy">
                <strong>{{ stat.label }}</strong>
                <span>{{ stat.note }}</span>
              </div>
            </div>
          </div>
        </header>

        <div class="report-controlbar">
          <div class="report-control">
            <span class="report-control__label">报告周期</span>
            <div class="report-ranges" role="tablist" aria-label="选择报告周期">
              <button
                v-for="range in RANGES"
                :key="range.days"
                type="button"
                role="tab"
                class="report-range"
                :class="{ 'report-range--active': days === range.days }"
                :aria-selected="days === range.days"
                :disabled="loading"
                @click="days = range.days"
              >
                <strong>{{ range.days }}</strong>
                <span>天</span>
              </button>
            </div>
            <span class="report-range-hint">{{ activeRange.hint }}</span>
          </div>

          <div class="report-control report-control--project">
            <label class="report-control__label" for="report-project">项目范围</label>
            <NSelect
              id="report-project"
              v-model:value="projectId"
              class="report-project-select"
              size="small"
              :options="metaStore.projectOptions"
              placeholder="全部项目"
              :disabled="loading"
              clearable
            />
          </div>

          <div class="report-source">
            <SvgIcon icon="mdi:database-check-outline" />
            <span>{{ dataSourcesLabel }}</span>
          </div>
        </div>

        <div class="report-main">
          <section class="report-lead">
            <header class="report-section-heading">
              <span class="report-section-heading__index">01</span>
              <div>
                <h2>执行摘要</h2>
                <p>{{ activeRange.label }} · {{ projectLabel }}</p>
              </div>
              <i />
            </header>

            <div v-if="report" class="report-copy">
              <MarkdownBlock :source="report.text" />
            </div>
            <div v-else class="report-empty">
              <span>{{ loading ? '正在整理本期简报' : '本期简报尚未生成' }}</span>
              <p>
                {{
                  loading
                    ? '正在汇总台账、工时和代码活动，请稍候。'
                    : '选择报告周期和项目范围后，点击“生成周报”开始汇总。'
                }}
              </p>
            </div>

            <footer class="report-lead__note">
              <span>EDITED DRAFT</span>
              <p>这份内容由系统生成草稿，发出前请结合实际情况复核。</p>
            </footer>
          </section>

          <aside class="report-pulse">
            <header class="report-section-heading report-section-heading--compact">
              <span class="report-section-heading__index">02</span>
              <div>
                <h2>开发脉搏</h2>
                <p>SVN / WORKLOG</p>
              </div>
            </header>

            <template v-if="development">
              <div class="report-pulse__total">
                <span>本周期代码提交</span>
                <div>
                  <strong>{{ formatNumber(development.revisions) }}</strong>
                  <small>次</small>
                </div>
                <p v-if="development.revisions">开发活动仍在发生，明细已进入下方底稿。</p>
                <p v-else>本期没有检测到 SVN 提交。</p>
              </div>

              <dl class="report-pulse__facts">
                <div>
                  <dt>活跃成员</dt>
                  <dd>{{ formatNumber(development.active_users) }}<small> 人</small></dd>
                </div>
                <div>
                  <dt>变更文件</dt>
                  <dd>{{ formatNumber(development.changed_files) }}<small> 个</small></dd>
                </div>
                <div>
                  <dt>关联台账</dt>
                  <dd>{{ formatNumber(development.linked_items) }}<small> 条</small></dd>
                </div>
                <div>
                  <dt>报工投入</dt>
                  <dd>{{ formatNumber(development.worklog_days) }}<small> 人天</small></dd>
                </div>
              </dl>

              <div class="report-diff">
                <div class="report-diff__head">
                  <span>代码变更</span>
                  <span v-if="development.binary_files">{{ development.binary_files }} 个二进制文件</span>
                </div>
                <div class="report-diff__track" aria-hidden="true">
                  <i class="report-diff__added" :style="{ width: addedWidth }" />
                  <i class="report-diff__deleted" :style="{ width: deletedWidth }" />
                </div>
                <div class="report-diff__legend">
                  <span><i />+{{ formatNumber(development.added_lines) }} 行</span>
                  <span><i />−{{ formatNumber(development.deleted_lines) }} 行</span>
                </div>
              </div>
            </template>

            <div v-else class="report-pulse__empty">
              <SvgIcon icon="mdi:source-repository" />
              <p>本期没有可用的代码活动数据</p>
            </div>
          </aside>
        </div>

        <section class="report-ledger">
          <header class="report-ledger__heading">
            <div class="report-section-heading__index">03</div>
            <div>
              <h2>本期底稿</h2>
              <p>正文之外的可核对明细，按台账口径归档。</p>
            </div>
            <span class="report-ledger__total">
              {{ sectionViews.reduce((total, section) => total + section.lines.length, 0) }} 条明细
            </span>
          </header>

          <div v-if="sectionViews.length" class="report-ledger__grid">
            <section
              v-for="section in sectionViews"
              :key="section.title"
              class="report-ledger__section"
              :class="`report-ledger__section--${section.tone}`"
            >
              <header>
                <span class="report-ledger__index">{{ section.index }}</span>
                <SvgIcon :icon="section.icon" />
                <div>
                  <h3>{{ section.title }}</h3>
                  <p>{{ section.hint }}</p>
                </div>
                <strong>{{ section.lines.length }}</strong>
              </header>

              <ol v-if="section.lines.length">
                <li v-for="(line, index) in section.lines" :key="`${section.title}-${index}`">
                  <span>{{ String(index + 1).padStart(2, '0') }}</span>
                  <p>{{ line }}</p>
                </li>
              </ol>
              <p v-else class="report-ledger__empty">本期暂无记录</p>

              <RouterLink
                v-if="section.lines.length && section.linkable"
                class="report-ledger__link"
                :to="{ name: 'records_ledger', query: section.query }"
              >
                在台账中核对
                <SvgIcon icon="mdi:arrow-top-right" />
              </RouterLink>
            </section>
          </div>
          <p v-else class="report-ledger__empty">本期还没有可展开的明细。</p>
        </section>

        <footer class="report-colophon">
          <span>TRACEHUB · PERIODICAL REPORT</span>
          <span>DATA THROUGH {{ endDate }}</span>
          <span>INTERNAL USE ONLY</span>
        </footer>
      </article>
    </NSpin>
  </div>
</template>

<style src="./modules/report-theme.css"></style>
