<script setup lang="ts">
import { computed } from 'vue';
import dayjs from 'dayjs';

defineOptions({
  name: 'WorkbenchHero'
});

const props = defineProps<{
  summary: Api.Reminder.Summary;
  overview: Api.Stats.Overview | null;
  trend: Api.Stats.TrendPoint[];
  scopeLabel: string;
}>();

const emit = defineEmits<{
  focusQueue: [];
}>();

const weekdayLabels = ['日', '一', '二', '三', '四', '五', '六'];

const createdTotal = computed(() => props.trend.reduce((total, point) => total + point.created, 0));
const completedTotal = computed(() => props.trend.reduce((total, point) => total + point.completed, 0));
const chartMax = computed(() =>
  Math.max(1, ...props.trend.flatMap(point => [point.created, point.completed]))
);

const trendBars = computed(() =>
  props.trend.map(point => ({
    day: point.day,
    label: weekdayLabels[dayjs(point.day).day()],
    title: `${point.day}：新增 ${point.created}，收口 ${point.completed}`,
    createdHeight: `${(point.created / chartMax.value) * 100}%`,
    completedHeight: `${(point.completed / chartMax.value) * 100}%`
  }))
);

const headline = computed(() =>
  props.summary.total ? `先推进 ${props.summary.total} 条` : '今天的行动面很干净'
);

const description = computed(() => {
  if (!props.summary.total) {
    return '没有超期、临期或长期停滞的记录。可以补一次进展，或从项目风险里找下一步。';
  }

  return `${props.scopeLabel}里有 ${props.summary.overdue} 条超期、${props.summary.due_today} 条今天到期、${props.summary.stale} 条长期停滞。`;
});
</script>

<template>
  <section class="workbench-hero card">
    <div class="workbench-hero__copy">
      <div class="workbench-hero__eyebrow">
        <span class="workbench-hero__pulse" />
        今日聚焦
        <span class="workbench-hero__scope">{{ scopeLabel }}</span>
      </div>

      <h1>{{ headline }}</h1>
      <p>{{ description }}</p>

      <div class="workbench-hero__actions">
        <NButton type="primary" @click="emit('focusQueue')">
          <template #icon><SvgIcon icon="mdi:format-list-checks" /></template>
          进入行动队列
        </NButton>
        <RouterLink
          class="workbench-hero__ledger-link"
          :to="{ name: 'records_ledger', query: { status: ['pending', 'in_progress', 'on_hold'] } }"
        >
          查看全部未闭环
          <SvgIcon icon="mdi:arrow-top-right" />
        </RouterLink>
      </div>

      <div class="workbench-hero__rail">
        <span class="workbench-hero__rail-item" data-kind="overdue">
          <i />
          超期 <strong>{{ summary.overdue }}</strong>
        </span>
        <span class="workbench-hero__rail-item" data-kind="due_today">
          <i />
          今日 <strong>{{ summary.due_today }}</strong>
        </span>
        <span class="workbench-hero__rail-item" data-kind="due_soon">
          <i />
          3 天内 <strong>{{ summary.due_soon }}</strong>
        </span>
        <span class="workbench-hero__rail-item" data-kind="stale">
          <i />
          停滞 <strong>{{ summary.stale }}</strong>
        </span>
      </div>
    </div>

    <aside class="workbench-hero__trend">
      <header class="workbench-hero__trend-head">
        <div>
          <span class="workbench-hero__trend-kicker">团队流转</span>
          <strong>近 7 天</strong>
        </div>
        <span class="workbench-hero__open-total">{{ overview?.open_total ?? 0 }} 条未闭环</span>
      </header>

      <div class="workbench-hero__trend-totals">
        <span>
          <i class="is-created" />
          新增 <strong>{{ createdTotal }}</strong>
        </span>
        <span>
          <i class="is-completed" />
          收口 <strong>{{ completedTotal }}</strong>
        </span>
      </div>

      <div class="workbench-hero__chart" aria-label="近七天新增与收口趋势">
        <div v-for="bar in trendBars" :key="bar.day" class="workbench-hero__bar-group" :title="bar.title">
          <div class="workbench-hero__bars">
            <span class="workbench-hero__bar is-created" :style="{ height: bar.createdHeight }" />
            <span class="workbench-hero__bar is-completed" :style="{ height: bar.completedHeight }" />
          </div>
          <span class="workbench-hero__bar-label">{{ bar.label }}</span>
        </div>
      </div>
    </aside>
  </section>
</template>

<style scoped>
.workbench-hero {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1.35fr) minmax(300px, 0.8fr);
  gap: 28px;
  overflow: hidden;
  padding: 24px;
  border-color: var(--th-wb-hero-border);
  background: var(--th-wb-hero-bg);
  box-shadow: var(--th-wb-shadow);
}

.workbench-hero::before {
  position: absolute;
  inset: 0;
  pointer-events: none;
  background-image: radial-gradient(var(--th-wb-dot) 0.8px, transparent 0.8px);
  background-size: 15px 15px;
  content: '';
  mask-image: linear-gradient(90deg, rgb(0 0 0 / 0.68), transparent 54%);
}

.workbench-hero::after {
  position: absolute;
  top: -90px;
  right: -70px;
  width: 260px;
  height: 260px;
  border: 1px solid var(--th-wb-glow);
  border-radius: 50%;
  box-shadow:
    0 0 0 40px color-mix(in srgb, var(--th-wb-glow) 38%, transparent),
    0 0 0 82px color-mix(in srgb, var(--th-wb-glow) 18%, transparent);
  content: '';
  pointer-events: none;
}

.workbench-hero__copy,
.workbench-hero__trend {
  position: relative;
  z-index: 1;
}

.workbench-hero__copy {
  display: flex;
  min-width: 0;
  flex-direction: column;
  align-items: flex-start;
}

.workbench-hero__eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--th-wb-hero-muted);
  font-size: 11px;
  font-weight: 650;
  letter-spacing: 0.12em;
}

.workbench-hero__pulse {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: rgb(var(--primary-color));
  box-shadow: 0 0 0 5px color-mix(in srgb, rgb(var(--primary-color)) 10%, transparent);
}

.workbench-hero__scope {
  border-radius: 999px;
  padding: 2px 7px;
  color: rgb(var(--primary-color));
  background: color-mix(in srgb, rgb(var(--primary-color)) 8%, transparent);
  font-weight: 600;
  letter-spacing: 0;
}

.workbench-hero h1 {
  margin: 13px 0 7px;
  color: var(--th-wb-hero-ink);
  font-size: clamp(26px, 3vw, 38px);
  line-height: 1.12;
  font-weight: 720;
  letter-spacing: -0.035em;
}

.workbench-hero p {
  max-width: 560px;
  margin: 0;
  color: var(--th-wb-hero-muted);
  font-size: 13px;
  line-height: 1.75;
}

.workbench-hero__actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 14px;
  margin-top: 18px;
}

.workbench-hero__ledger-link {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--th-wb-hero-muted);
  font-size: 12px;
  text-decoration: none;
  transition: color 0.16s ease;
}

.workbench-hero__ledger-link:hover {
  color: rgb(var(--primary-color));
}

.workbench-hero__rail {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  margin-top: auto;
  padding-top: 20px;
  color: var(--th-wb-hero-muted);
  font-size: 11px;
}

.workbench-hero__rail-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.workbench-hero__rail-item i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--th-wb-hero-muted);
}

.workbench-hero__rail-item strong {
  color: var(--th-wb-hero-ink);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.workbench-hero__rail-item[data-kind='overdue'] i {
  background: var(--th-danger);
}

.workbench-hero__rail-item[data-kind='due_today'] i {
  background: var(--th-warn);
}

.workbench-hero__rail-item[data-kind='due_soon'] i {
  background: rgb(var(--primary-color));
}

.workbench-hero__rail-item[data-kind='stale'] i {
  background: var(--th-muted);
}

.workbench-hero__trend {
  display: flex;
  min-width: 0;
  flex-direction: column;
  justify-content: center;
  border-left: 1px solid var(--th-wb-divider);
  padding-left: 28px;
}

.workbench-hero__trend-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.workbench-hero__trend-head > div {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.workbench-hero__trend-kicker {
  color: var(--th-wb-hero-muted);
  font-size: 10px;
  letter-spacing: 0.12em;
}

.workbench-hero__trend-head strong {
  color: var(--th-wb-hero-ink);
  font-size: 16px;
}

.workbench-hero__open-total {
  border-radius: 999px;
  padding: 3px 8px;
  color: var(--th-wb-hero-muted);
  background: var(--th-wb-soft);
  font-size: 10px;
  white-space: nowrap;
}

.workbench-hero__trend-totals {
  display: flex;
  gap: 16px;
  margin-top: 12px;
  color: var(--th-wb-hero-muted);
  font-size: 11px;
}

.workbench-hero__trend-totals span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.workbench-hero__trend-totals i {
  width: 6px;
  height: 6px;
  border-radius: 2px;
}

.workbench-hero__trend-totals strong {
  color: var(--th-wb-hero-ink);
  font-variant-numeric: tabular-nums;
}

.is-created {
  background: var(--th-wb-created);
}

.is-completed {
  background: var(--th-wb-completed);
}

.workbench-hero__chart {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 9px;
  height: 128px;
  margin-top: 12px;
  border-bottom: 1px solid var(--th-wb-divider);
}

.workbench-hero__bar-group {
  display: flex;
  min-width: 0;
  flex-direction: column;
  justify-content: flex-end;
  gap: 6px;
}

.workbench-hero__bars {
  display: flex;
  height: 98px;
  align-items: flex-end;
  justify-content: center;
  gap: 3px;
}

.workbench-hero__bar {
  display: block;
  width: min(12px, 42%);
  min-height: 2px;
  border-radius: 4px 4px 1px 1px;
  opacity: 0.88;
  transform-origin: bottom;
  animation: bar-rise 0.48s cubic-bezier(0.2, 0.7, 0.2, 1) both;
}

.workbench-hero__bar-label {
  padding-bottom: 7px;
  color: var(--th-wb-hero-muted);
  font-size: 10px;
  text-align: center;
}

@keyframes bar-rise {
  from {
    transform: scaleY(0);
  }
}

@media (max-width: 960px) {
  .workbench-hero {
    grid-template-columns: 1fr;
    gap: 20px;
  }

  .workbench-hero__trend {
    border-top: 1px solid var(--th-wb-divider);
    border-left: 0;
    padding-top: 18px;
    padding-left: 0;
  }
}

@media (max-width: 520px) {
  .workbench-hero {
    padding: 20px 17px;
  }

  .workbench-hero__actions {
    align-items: flex-start;
    flex-direction: column;
  }

  .workbench-hero__rail {
    gap: 8px 14px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .workbench-hero__bar {
    animation: none;
  }
}
</style>
