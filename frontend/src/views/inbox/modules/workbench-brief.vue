<script setup lang="ts">
import { computed } from 'vue';
import { QUEUE_FILTERS } from './workbench-meta';
import type { QueueFilter, QueueKind } from './workbench-meta';

defineOptions({
  name: 'WorkbenchBrief'
});

const props = defineProps<{
  summary: Api.Reminder.Summary;
  scopeLabel: string;
  date: {
    month: string;
    day: string;
    weekday: string;
  };
  activeKind: QueueKind;
}>();

const emit = defineEmits<{
  selectKind: [kind: Api.Reminder.Kind];
}>();

const signals = computed(() =>
  QUEUE_FILTERS.filter((filter): filter is QueueFilter & { key: Api.Reminder.Kind } => filter.key !== 'all')
);
const headline = computed(() =>
  props.summary.total ? `${props.summary.total} 条事项需要关注` : '当前没有需要提醒的事项'
);
const description = computed(() =>
  props.summary.total
    ? '优先处理超期与今日到期，再查看未来 3 天到期和长期停滞事项。'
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
      <button
        v-for="signal in signals"
        :key="signal.key"
        type="button"
        :aria-pressed="activeKind === signal.key"
        :class="{ 'is-active': activeKind === signal.key }"
        :data-kind="signal.key"
        :disabled="countOf(signal.key) === 0"
        @click="emit('selectKind', signal.key)"
      >
        <span>
          <i />
          {{ signal.label }}
        </span>
        <strong>{{ countOf(signal.key) }}</strong>
      </button>
    </div>
  </section>
</template>

<style scoped>
.daily-brief {
  position: relative;
  display: grid;
  grid-template-columns: 96px minmax(0, 1fr) minmax(380px, 0.9fr);
  align-items: stretch;
  gap: 22px;
  overflow: hidden;
  padding: 14px 20px;
  border-color: var(--th-wb-brief-border);
  background: var(--th-wb-brief-bg);
  box-shadow: var(--th-wb-shadow);
}

.daily-brief.is-empty {
  grid-template-columns: 76px minmax(0, 1fr);
}

.daily-brief.is-empty h1 {
  font-size: 22px;
}

.daily-brief::before {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: radial-gradient(var(--th-wb-dot) 0.8px, transparent 0.8px);
  background-size: 16px 16px;
  content: '';
  mask-image: linear-gradient(90deg, transparent 36%, rgb(0 0 0 / 0.8));
}

.daily-brief::after {
  position: absolute;
  top: -110px;
  right: -80px;
  width: 280px;
  height: 280px;
  border: 1px solid var(--th-wb-glow);
  border-radius: 50%;
  box-shadow: 0 0 0 42px color-mix(in srgb, var(--th-wb-glow) 34%, transparent);
  content: '';
  pointer-events: none;
}

.daily-brief__date {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  border-right: 1px solid var(--th-wb-accent-line);
  padding-right: 18px;
  color: rgb(var(--primary-color));
  font-variant-numeric: tabular-nums;
}

.daily-brief__date span {
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.12em;
}

.daily-brief__date strong {
  margin: 1px 0 2px;
  color: var(--th-wb-ink);
  font-size: 40px;
  line-height: 1;
  font-weight: 720;
  letter-spacing: -0.05em;
}

.daily-brief__date small {
  color: var(--th-wb-muted);
  font-size: 11px;
}

.daily-brief__copy {
  position: relative;
  z-index: 1;
  display: flex;
  min-width: 0;
  align-items: flex-start;
  justify-content: center;
  flex-direction: column;
}

.daily-brief__eyebrow {
  display: flex;
  align-items: center;
  gap: 6px;
  color: var(--th-wb-muted);
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.1em;
}

.daily-brief__eyebrow svg {
  color: rgb(var(--primary-color));
  font-size: 14px;
}

.daily-brief__eyebrow span {
  border-radius: 999px;
  padding: 2px 7px;
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
  font-weight: 600;
  letter-spacing: 0;
}

.daily-brief h1 {
  margin: 8px 0 4px;
  color: var(--th-wb-ink);
  font-size: clamp(23px, 2.4vw, 31px);
  line-height: 1.2;
  font-weight: 720;
  letter-spacing: -0.035em;
}

.daily-brief p {
  max-width: 600px;
  margin: 0;
  color: var(--th-wb-muted);
  font-size: 12px;
  line-height: 1.7;
}

.daily-brief__signals {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-content: center;
  gap: 8px;
}

.daily-brief__signals button {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  border: 1px solid var(--th-wb-accent-line);
  border-radius: 9px;
  padding: 9px 11px;
  color: var(--th-wb-muted);
  background: color-mix(in srgb, var(--th-panel) 58%, transparent);
  text-align: left;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    box-shadow 0.16s ease;
}

.daily-brief__signals button:hover,
.daily-brief__signals button.is-active {
  border-color: color-mix(in srgb, rgb(var(--primary-color)) 30%, var(--th-wb-accent-line));
  background: color-mix(in srgb, rgb(var(--primary-color)) 6%, var(--th-panel));
}

.daily-brief__signals button:disabled {
  cursor: default;
  opacity: 0.72;
}

.daily-brief__signals button:disabled:hover {
  border-color: var(--th-wb-accent-line);
  background: color-mix(in srgb, var(--th-panel) 58%, transparent);
}

.daily-brief__signals button.is-active {
  box-shadow: inset 0 0 0 1px color-mix(in srgb, rgb(var(--primary-color)) 12%, transparent);
}

.daily-brief__signals span {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 5px;
  overflow: hidden;
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.daily-brief__signals i {
  width: 5px;
  height: 5px;
  flex: none;
  border-radius: 50%;
  background: var(--th-wb-muted);
}

.daily-brief__signals button[data-kind='overdue'] i {
  background: var(--th-danger);
}

.daily-brief__signals button[data-kind='due_today'] i {
  background: var(--th-warn);
}

.daily-brief__signals button[data-kind='due_soon'] i {
  background: rgb(var(--primary-color));
}

.daily-brief__signals strong {
  color: var(--th-wb-ink);
  font-size: 20px;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 1120px) {
  .daily-brief {
    grid-template-columns: 86px minmax(0, 1fr);
  }

  .daily-brief__signals {
    grid-column: 1 / -1;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    border-top: 1px solid var(--th-wb-accent-line);
    padding-top: 14px;
  }
}

@media (max-width: 560px) {
  .daily-brief {
    grid-template-columns: 68px minmax(0, 1fr);
    gap: 14px;
    padding: 16px;
  }

  .daily-brief__date {
    padding-right: 13px;
  }

  .daily-brief__date strong {
    font-size: 32px;
  }

  .daily-brief h1 {
    font-size: 22px;
  }

  .daily-brief__signals {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
