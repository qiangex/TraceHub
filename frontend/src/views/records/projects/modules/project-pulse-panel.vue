<script setup lang="ts">
import { computed } from 'vue';
import { mergeSummaries, openCount, statusSlices } from './project-metrics';

defineOptions({
  name: 'ProjectPulsePanel'
});

/**
 * 顶部总览：整页唯一一块浅蓝重点面板，卡片都退到它后面，视线才有落点。
 * 口径是整个项目全集（不跟着下面的筛选走），下面那面墙才是"正在看的这部分"。
 */
const props = defineProps<{ summaries: Api.Project.Summary[] }>();

const merged = computed(() => mergeSummaries(props.summaries));
const slices = computed(() => statusSlices(merged.value));
const projectCount = computed(() => props.summaries.filter(entry => entry.project_id).length);
const open = computed(() => openCount(merged.value));
</script>

<template>
  <section class="th-hero relative overflow-hidden rd-16px border px-28px py-22px">
    <div class="relative flex flex-wrap items-center gap-x-36px gap-y-16px">
      <div class="flex items-baseline gap-10px">
        <strong class="text-42px leading-44px font-600 tabular-nums tracking-tight">{{ open }}</strong>
        <span class="text-13px th-hero-muted">条未闭环</span>
      </div>

      <div class="min-w-240px flex-1">
        <div class="th-hero-bar">
          <span
            v-for="slice in slices"
            :key="slice.status"
            :style="{ flexGrow: slice.count, background: slice.color }"
            :title="`${slice.label} ${slice.count}`"
          />
        </div>

        <div class="mt-10px flex flex-wrap items-center gap-x-18px gap-y-6px text-12px">
          <span v-for="slice in slices" :key="slice.status" class="inline-flex items-center gap-6px th-hero-muted">
            <span class="h-6px w-6px rd-2px" :style="{ background: slice.color }" />
            {{ slice.label }}
            <b class="font-600 tabular-nums th-hero-ink">{{ slice.count }}</b>
          </span>
          <span v-if="!slices.length" class="th-hero-muted">暂无记录</span>
        </div>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-8px">
        <span v-if="merged.overdue" class="th-hero-chip th-hero-chip--danger">
          <SvgIcon icon="mdi:alert-circle-outline" class="text-12px" />
          超期 {{ merged.overdue }}
        </span>
        <span v-if="merged.stale" class="th-hero-chip th-hero-chip--warn">
          <SvgIcon icon="mdi:clock-alert-outline" class="text-12px" />
          停滞 {{ merged.stale }}
        </span>
        <span class="text-12px th-hero-muted">{{ projectCount }} 个项目 · 共 {{ merged.total }} 条记录</span>
      </div>
    </div>
  </section>
</template>

<style scoped>
.th-hero {
  background-image: var(--th-page-hero-bg);
  border-color: var(--th-page-hero-border);
  color: var(--th-page-hero-ink);
  box-shadow: var(--th-page-shadow-card);
}

/* 右上角一团主色光晕，浅色面不至于太平 */
.th-hero::after {
  content: '';
  position: absolute;
  inset-block-start: -140px;
  inset-inline-end: -40px;
  width: 320px;
  height: 320px;
  border-radius: 50%;
  background: radial-gradient(circle, var(--th-page-hero-glow), transparent 68%);
  pointer-events: none;
}

.th-hero-bar {
  display: flex;
  gap: 2px;
  height: 6px;
  overflow: hidden;
  border-radius: 9999px;
  background: var(--th-page-hero-track);
  transform-origin: left center;
  animation: th-bar-in 0.5s cubic-bezier(0.22, 0.68, 0.35, 1) both;
}

.th-hero-bar > span {
  flex-basis: 0;
  min-width: 3px;
  transition: flex-grow 0.3s ease;
}

.th-hero-muted {
  color: var(--th-page-hero-muted);
}

.th-hero-ink {
  color: var(--th-page-hero-ink);
}

.th-hero-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border-radius: 9999px;
  padding: 1px 9px;
  font-size: 12px;
  line-height: 19px;
  font-weight: 500;
}

.th-hero-chip--danger {
  color: var(--th-page-hero-danger);
  background: var(--th-page-hero-danger-bg);
}

.th-hero-chip--warn {
  color: var(--th-page-hero-warn);
  background: var(--th-page-hero-warn-bg);
}

@keyframes th-bar-in {
  from {
    opacity: 0.35;
    transform: scaleX(0);
  }

  to {
    opacity: 1;
    transform: scaleX(1);
  }
}

@media (prefers-reduced-motion: reduce) {
  .th-hero-bar {
    animation: none;
  }
}
</style>
