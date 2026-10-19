<script setup lang="ts">
import { computed } from 'vue';

defineOptions({
  name: 'WorklogOverview'
});

const props = defineProps<{
  summary: Api.Worklog.Summary | null;
  periodLabel: string;
  selectedProjectLabel: string;
  selectedUserLabel: string;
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

const projectRows = computed(() => props.summary?.by_project ?? []);
const maxProjectDays = computed(() => Math.max(...projectRows.value.map(row => row.days), 1));

function projectWidth(days: number) {
  return `${Math.max((days / maxProjectDays.value) * 100, 4)}%`;
}

function projectColor(index: number) {
  return PROJECT_COLORS[index % PROJECT_COLORS.length];
}
</script>

<template>
  <section class="worklog-overview relative mx-16px mt-14px shrink-0 overflow-hidden max-sm:mx-12px">
    <div class="worklog-overview__content">
      <div class="worklog-period-chip">
        <SvgIcon icon="mdi:calendar-month-outline" />
        <span>{{ periodLabel }}</span>
        <span class="worklog-period-chip__dot" />
        <span>{{ selectedProjectLabel }}</span>
      </div>

      <p class="mt-14px mb-0 text-12px font-500 text-[var(--worklog-muted)]">{{ overviewTitle }}</p>
      <div class="mt-4px flex items-end gap-7px">
        <span class="worklog-total-value tabular-nums">{{ totalDaysLabel }}</span>
        <span class="mb-4px text-13px font-500 text-[var(--worklog-muted)]">人天</span>
      </div>

      <div class="worklog-stats mt-18px">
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
          <strong>{{ projectRows.length }}</strong>
          <span>个项目</span>
        </div>
      </div>
    </div>

    <div class="worklog-projects">
      <div class="flex items-baseline gap-8px">
        <h3 class="m-0 text-13px font-600 text-[var(--worklog-ink)]">项目投入</h3>
        <span class="text-11px text-[var(--worklog-muted)]">{{ selectedUserLabel }}</span>
      </div>

      <p v-if="!projectRows.length" class="mt-18px mb-0 text-12px text-[var(--worklog-muted)]">
        当前区间还没有归入项目的工时
      </p>
      <div v-else class="worklog-project-scroll mt-13px space-y-11px">
        <div v-for="(row, index) in projectRows" :key="row.key || row.label">
          <div class="flex items-center gap-7px text-11px">
            <span class="h-7px w-7px shrink-0 rd-full" :style="{ background: projectColor(index) }" />
            <span class="min-w-0 flex-1 truncate font-500 text-[var(--worklog-ink-soft)]">{{ row.label }}</span>
            <span class="shrink-0 text-[var(--worklog-muted)]">{{ row.count }} 笔</span>
            <span class="w-48px shrink-0 text-right font-600 tabular-nums text-[var(--worklog-ink)]">
              {{ row.days }}
            </span>
          </div>
          <div class="worklog-project-track mt-5px">
            <div class="h-full rd-full" :style="{ width: projectWidth(row.days), background: projectColor(index) }" />
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<style scoped></style>
