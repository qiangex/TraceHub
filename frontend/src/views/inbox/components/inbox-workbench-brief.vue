<script setup lang="ts">
import { computed } from 'vue';
import { QUEUE_FILTERS, STALE_DAYS } from '../modules/workbench-meta';
import type { QueueFilter } from '../modules/workbench-meta';

defineOptions({
  name: 'InboxWorkbenchBrief'
});

const props = defineProps<{
  summary: Api.Reminder.Summary;
  scopeLabel: string;
  date: {
    month: string;
    day: string;
    weekday: string;
  };
}>();

const signals = computed(() =>
  QUEUE_FILTERS.filter((filter): filter is QueueFilter & { key: Api.Reminder.Kind } => filter.key !== 'all')
);
const headline = computed(() =>
  props.summary.total ? `${props.summary.total} 条事项需要关注` : '当前没有需要提醒的事项'
);
const description = computed(() =>
  props.summary.total
    ? `优先处理超期与今日到期，再查看未来 3 天到期和 ${STALE_DAYS} 天未更新事项。`
    : '提醒不等于全部待办，可以继续推进未闭环记录。'
);

function countOf(kind: Api.Reminder.Kind): number {
  return props.summary[kind];
}
</script>

<template>
  <section class="daily-brief card" :class="{ 'is-empty': !summary.total }">
    <div class="daily-brief__date" aria-label="今天">
      <span>{{ date.month }}</span>
      <strong>{{ date.day }}</strong>
      <small>{{ date.weekday }}</small>
    </div>

    <div class="daily-brief__copy">
      <div class="daily-brief__eyebrow">
        <SvgIcon icon="mdi:weather-sunset-up" />
        今日行动简报
        <span>{{ scopeLabel }}</span>
      </div>
      <h1>{{ headline }}</h1>
      <p>{{ description }}</p>
    </div>

    <div v-if="summary.total" class="daily-brief__signals" aria-label="今日关注统计">
      <div v-for="signal in signals" :key="signal.key" class="daily-brief__signal" :data-kind="signal.key">
        <span>
          <i />
          {{ signal.label }}
        </span>
        <strong>{{ countOf(signal.key) }}</strong>
      </div>
    </div>
  </section>
</template>

