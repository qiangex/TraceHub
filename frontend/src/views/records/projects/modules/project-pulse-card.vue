<script setup lang="ts">
import { computed } from 'vue';
import { RISK_META, gaugeGradient, openCount, openRatio, riskOf, statusSlices } from './project-metrics';

defineOptions({
  name: 'ProjectPulseCard'
});

/**
 * 一张项目卡：左边缘是风险色带，中间是状态构成环 + 图例，底部是待办提示和入口。
 *
 * 「未归类」不是真项目（后端用 project_id = 0 表示），没有负责人也改不了，
 * 所以走虚线卡片、不挂操作按钮。
 */
const props = defineProps<{
  summary: Api.Project.Summary;
  project: Api.Project.ListItem | null;
  /** 入场动画的错峰序号 */
  index: number;
}>();

const emit = defineEmits<{ edit: []; remove: [] }>();

const slices = computed(() => statusSlices(props.summary));
const risk = computed(() => RISK_META[riskOf(props.summary)]);
const gauge = computed(() => gaugeGradient(props.summary, risk.value.arc));
const open = computed(() => openCount(props.summary));
const ratio = computed(() => Math.round(openRatio(props.summary) * 100));
</script>

<template>
  <article
    class="th-card group"
    :class="{ 'th-card--ghost': !project }"
    :style="{ '--th-i': index }"
  >
    <span class="th-card__rail" :class="risk.rail" />

    <header class="flex items-start gap-8px">
      <div class="min-w-0 flex-1">
        <RouterLink
          v-if="project"
          class="block truncate text-15px leading-22px font-600 text-ink transition-colors hover:text-primary"
          :to="{ name: 'records_ledger', query: { project_id: project.id } }"
        >
          {{ summary.name }}
        </RouterLink>
        <span v-else class="block truncate text-15px leading-22px font-600 text-muted">{{ summary.name }}</span>

        <p class="mt-4px flex items-center gap-6px text-12px text-muted">
          <span class="truncate">{{ project?.owner?.display_name ?? '暂无负责人' }}</span>
          <span class="text-line-strong">·</span>
          <span class="truncate">{{ project?.dept_name ?? summary.dept_name ?? '未归属部门' }}</span>
          <span class="text-line-strong">·</span>
          <span class="shrink-0 tabular-nums">共 {{ summary.total }} 条</span>
        </p>

        <p v-if="project?.description" class="th-clamp mt-6px text-12px leading-18px text-muted">
          {{ project.description }}
        </p>
      </div>

      <!-- 窄屏没有 hover，常驻 -->
      <div
        v-if="project"
        class="flex shrink-0 gap-2px opacity-0 transition-opacity group-hover:opacity-100 focus-within:opacity-100 lt-lg:opacity-100"
      >
        <NButton size="tiny" quaternary title="编辑" @click="emit('edit')">
          <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
        </NButton>
        <NButton size="tiny" quaternary type="error" title="删除" @click="emit('remove')">
          <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
        </NButton>
      </div>
    </header>

    <div class="mt-16px flex items-center gap-18px">
      <div class="th-gauge" :style="{ '--th-gauge': gauge }" :title="`未闭环 ${open} / 共 ${summary.total} 条（${ratio}%）`">
        <div class="th-gauge__hole absolute inset-8px flex flex-col items-center justify-center rd-full">
          <strong class="text-24px leading-26px font-600 tabular-nums" :class="risk.text">{{ open }}</strong>
          <span class="text-11px leading-14px text-muted">未闭环</span>
        </div>
      </div>

      <ul class="m-0 min-w-0 flex-1 list-none p-0">
        <li v-for="slice in slices" :key="slice.status" class="flex items-center gap-8px py-4px text-12px">
          <span class="w-40px shrink-0 truncate text-ink-soft">{{ slice.label }}</span>
          <span class="h-5px min-w-0 flex-1 rd-full" :style="{ background: slice.track }">
            <span class="block h-full rd-full" :style="{ width: `${slice.ratio * 100}%`, background: slice.color }" />
          </span>
          <span class="w-14px shrink-0 text-right font-600 tabular-nums text-ink">{{ slice.count }}</span>
        </li>
        <li v-if="!slices.length" class="py-4px text-12px text-muted">还没有记录</li>
      </ul>
    </div>

    <div class="mt-auto">
      <footer class="mt-16px flex flex-wrap items-center gap-x-8px gap-y-6px border-t border-line pt-12px">
        <span v-if="summary.overdue" class="th-chip th-chip--danger">
          <SvgIcon icon="mdi:alert-circle-outline" class="text-12px" />
          超期 {{ summary.overdue }}
        </span>
        <span v-if="summary.stale" class="th-chip th-chip--warn">
          <SvgIcon icon="mdi:clock-alert-outline" class="text-12px" />
          停滞 {{ summary.stale }}
        </span>
        <span v-if="!summary.overdue && !summary.stale" class="text-12px" :class="risk.text">{{ risk.label }}</span>

        <RouterLink
          v-if="project"
          class="th-go ml-auto inline-flex items-center gap-2px text-12px text-muted transition-colors hover:text-primary"
          :to="{ name: 'records_ledger', query: { project_id: project.id } }"
        >
          进入台账
          <SvgIcon icon="mdi:arrow-right" class="text-13px" />
        </RouterLink>
        <span v-else class="ml-auto text-12px text-muted">把记录归到项目里</span>
      </footer>
    </div>
  </article>
</template>

<style scoped>
.th-card {
  /* 仪表中间那个洞是用卡片底色"挖"出来的，两者必须一致，所以只在这一处定义 */
  --th-card-bg: var(--th-panel);

  position: relative;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 14px;
  padding: 20px 20px 16px 24px;
  background: var(--th-card-bg);
  box-shadow: var(--th-page-shadow-card);
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    box-shadow 0.18s ease;
  animation: th-card-in 0.34s cubic-bezier(0.22, 0.68, 0.35, 1) both;
  animation-delay: calc(var(--th-i, 0) * 45ms);
}

.th-card:hover {
  transform: translateY(-2px);
  border-color: var(--th-line-strong);
  box-shadow: var(--th-page-shadow-card-hover);
}

/* 未归类是"桶"不是项目：不浮起来，用虚线和凹陷底色和真项目区分 */
.th-card--ghost {
  --th-card-bg: var(--th-sunken);

  border-style: dashed;
  border-color: var(--th-line-strong);
  box-shadow: none;
}

.th-card--ghost:hover {
  transform: none;
  box-shadow: none;
}

.th-card__rail {
  position: absolute;
  inset-block: 0;
  inset-inline-start: 0;
  width: 3px;
}

.th-gauge {
  position: relative;
  height: 96px;
  width: 96px;
  flex: none;
  border-radius: 50%;
  background-color: var(--th-card-bg);
  background-image: var(--th-gauge);
}

.th-gauge__hole {
  background: var(--th-card-bg);
}

/* 描述最多两行，别让长描述把卡片撑开 */
.th-clamp {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.th-go:hover svg {
  transform: translateX(2px);
}

/* 超期 / 停滞胶囊，底色取全局语义色，形状是本页自己的 */
.th-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border-radius: 9999px;
  padding: 1px 8px;
  font-size: 12px;
  line-height: 18px;
  font-weight: 500;
}

.th-chip--danger {
  color: var(--th-danger);
  background: var(--th-danger-soft);
}

.th-chip--warn {
  color: var(--th-warn);
  background: var(--th-warn-soft);
}

.th-go svg {
  transition: transform 0.18s ease;
}

@keyframes th-card-in {
  from {
    opacity: 0;
    transform: translateY(10px);
  }

  to {
    opacity: 1;
    transform: translateY(0);
  }
}

@media (prefers-reduced-motion: reduce) {
  .th-card {
    animation: none;
  }

  .th-go svg {
    transition: none;
  }
}
</style>
