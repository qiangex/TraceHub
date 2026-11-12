<script setup lang="ts">
import { computed, ref, watch } from 'vue';

defineOptions({
  name: 'WorklogOverview'
});

const dimension = defineModel<'project' | 'user'>('dimension', { required: true });

const props = defineProps<{
  summary: Api.Worklog.Summary | null;
  periodLabel: string;
  selectedProjectLabel: string;
  selectedUserLabel: string;
  selectedKindLabel: string;
  overviewTitle: string;
  totalDaysLabel: string;
}>();

const PROJECT_COLORS = [
  'var(--worklog-project-1)',
  'var(--worklog-project-2)',
  'var(--worklog-project-3)',
  'var(--worklog-project-4)',
  'var(--worklog-project-5)'
] as const;

const dimensionRows = computed(() =>
  dimension.value === 'project' ? (props.summary?.by_project ?? []) : (props.summary?.by_user ?? [])
);
const expanded = ref(false);
const visibleDimensionRows = computed(() =>
  expanded.value ? dimensionRows.value : dimensionRows.value.slice(0, 5)
);
const hiddenDimensionCount = computed(() => Math.max(0, dimensionRows.value.length - 5));
const maxDimensionDays = computed(() => Math.max(...dimensionRows.value.map(row => row.days), 1));
const hasWorklogs = computed(() => (props.summary?.total_count ?? 0) > 0);

watch(dimension, () => {
  expanded.value = false;
});

function dimensionWidth(days: number) {
  return `${Math.max((days / maxDimensionDays.value) * 100, 4)}%`;
}

function dimensionColor(index: number) {
  return PROJECT_COLORS[index % PROJECT_COLORS.length];
}

function dimensionPercent(days: number) {
  const total = Number(props.summary?.total_days ?? 0);

  if (!total) return '0%';

  return `${Math.round((Number(days) / total) * 100)}%`;
}
</script>

<template>
  <section class="worklog-summary">
    <article class="worklog-summary__main">
      <div class="worklog-summary__eyebrow">
        <span class="worklog-period-chip">
          <SvgIcon icon="mdi:calendar-month-outline" />
          {{ periodLabel }}
        </span>
        <span>{{ selectedProjectLabel }}</span>
        <i />
        <span>{{ selectedUserLabel }}</span>
        <i />
        <span>{{ selectedKindLabel }}</span>
      </div>

      <div class="worklog-summary__headline">
        <div>
          <p class="worklog-summary__title">{{ overviewTitle }}</p>
          <div class="worklog-summary__total">
            <strong class="tabular-nums">{{ totalDaysLabel }}</strong>
            <span>人天</span>
          </div>
        </div>
        <span class="worklog-summary__scope">
          <SvgIcon :icon="hasWorklogs ? 'mdi:chart-timeline-variant' : 'mdi:chart-box-outline'" />
          {{ hasWorklogs ? '投入已汇总' : '等待第一笔报工' }}
        </span>
      </div>

      <div class="worklog-stats">
        <div>
          <strong>{{ summary?.total_count ?? 0 }}</strong>
          <span>笔报工</span>
        </div>
        <i />
        <div>
          <strong>{{ summary?.item_count ?? 0 }}</strong>
          <span>个工作项</span>
        </div>
        <i />
        <div>
          <strong>{{ dimensionRows.length }}</strong>
          <span>{{ dimension === 'project' ? '个项目' : '位成员' }}</span>
        </div>
      </div>
    </article>

    <article class="worklog-summary__breakdown">
      <header class="worklog-summary__breakdown-head">
        <div>
          <span class="worklog-summary__breakdown-kicker">投入分布</span>
          <h3>{{ dimension === 'project' ? '项目投入' : '成员投入' }}</h3>
        </div>
        <NRadioGroup v-model:value="dimension" size="small">
          <NRadioButton value="project">按项目</NRadioButton>
          <NRadioButton value="user">按成员</NRadioButton>
        </NRadioGroup>
      </header>

      <div v-if="dimensionRows.length" class="worklog-project-scroll">
        <div
          v-for="(row, index) in visibleDimensionRows"
          :key="row.key || row.label"
          class="worklog-project-row"
        >
          <div class="worklog-project-row__meta">
            <span class="worklog-project-row__dot" :style="{ background: dimensionColor(index) }" />
            <span class="worklog-project-row__label">{{ row.label }}</span>
            <span class="worklog-project-row__count">{{ row.count }} 笔</span>
            <span class="worklog-project-row__percent">{{ dimensionPercent(row.days) }}</span>
            <strong class="worklog-project-row__days tabular-nums">{{ row.days }}</strong>
          </div>
          <div class="worklog-project-track">
            <div
              class="worklog-project-track__bar"
              :style="{ width: dimensionWidth(row.days), background: dimensionColor(index) }"
            />
          </div>
        </div>
        <button
          v-if="hiddenDimensionCount || expanded"
          type="button"
          class="worklog-summary__more"
          @click="expanded = !expanded"
        >
          {{ expanded ? '收起' : `查看全部 ${dimensionRows.length} 项` }}
          <SvgIcon :icon="expanded ? 'mdi:chevron-up' : 'mdi:chevron-down'" />
        </button>
      </div>

      <div v-else class="worklog-summary__empty">
        <span><SvgIcon icon="mdi:chart-donut-variant" /></span>
        <div>
          <strong>{{ dimension === 'project' ? '还没有项目投入' : '还没有成员报工' }}</strong>
          <p>
            {{
              dimension === 'project'
                ? '记一笔关联项目的工时后，这里会按项目汇总投入。'
                : '团队成员产生报工后，这里会显示每个人的投入占比。'
            }}
          </p>
        </div>
      </div>
    </article>
  </section>
</template>
