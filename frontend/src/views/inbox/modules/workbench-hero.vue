<script setup lang="ts">
import { computed } from 'vue';

defineOptions({
  name: 'WorkbenchHero'
});

const props = defineProps<{
  summary: Api.Reminder.Summary;
  scopeLabel: string;
}>();

const emit = defineEmits<{
  focusQueue: [];
}>();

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
      </div>
    </div>

    <div class="workbench-hero__metrics" aria-label="今日关注统计">
      <div class="workbench-hero__metric" data-kind="overdue">
        <span><i />超期</span>
        <strong>{{ summary.overdue }}</strong>
      </div>
      <div class="workbench-hero__metric" data-kind="due_today">
        <span><i />今日到期</span>
        <strong>{{ summary.due_today }}</strong>
      </div>
      <div class="workbench-hero__metric" data-kind="due_soon">
        <span><i />3 天内</span>
        <strong>{{ summary.due_soon }}</strong>
      </div>
      <div class="workbench-hero__metric" data-kind="stale">
        <span><i />长期停滞</span>
        <strong>{{ summary.stale }}</strong>
      </div>
    </div>
  </section>
</template>

<style scoped>
.workbench-hero {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(330px, 0.62fr);
  align-items: stretch;
  gap: 24px;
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

.workbench-hero__copy {
  position: relative;
  z-index: 1;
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
  font-size: 12px;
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

.workbench-hero__metrics {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-content: center;
  gap: 10px;
  border-left: 1px solid var(--th-wb-accent-line);
  padding-left: 24px;
}

.workbench-hero__metric {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  border: 1px solid var(--th-wb-accent-line);
  border-radius: 12px;
  padding: 12px 14px;
  background: color-mix(in srgb, var(--th-panel) 54%, transparent);
}

.workbench-hero__metric span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--th-wb-hero-muted);
  font-size: 12px;
  white-space: nowrap;
}

.workbench-hero__metric i {
  width: 5px;
  height: 5px;
  flex: none;
  border-radius: 50%;
  background: var(--th-wb-hero-muted);
}

.workbench-hero__metric[data-kind='overdue'] i {
  background: var(--th-danger);
}

.workbench-hero__metric[data-kind='due_today'] i {
  background: var(--th-warn);
}

.workbench-hero__metric[data-kind='due_soon'] i {
  background: rgb(var(--primary-color));
}

.workbench-hero__metric[data-kind='stale'] i {
  background: var(--th-muted);
}

.workbench-hero__metric strong {
  color: var(--th-wb-hero-ink);
  font-size: 24px;
  line-height: 1;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 860px) {
  .workbench-hero {
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
  }

  .workbench-hero__metrics {
    border-top: 1px solid var(--th-wb-accent-line);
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

  .workbench-hero__metric {
    padding: 10px 12px;
  }

  .workbench-hero__metric strong {
    font-size: 20px;
  }
}

</style>
