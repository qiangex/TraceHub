<script setup lang="ts">
import { computed } from 'vue';
import { OPEN_STATUSES } from '@/constants/business';
import { STALE_DAYS, attentionProjects, completionPercent, openCount } from './workbench-meta';

defineOptions({
  name: 'ProjectRadar'
});

const props = defineProps<{
  summaries: Api.Project.Summary[];
  error: boolean;
}>();

const emit = defineEmits<{ retry: [] }>();

const projects = computed(() => attentionProjects(props.summaries).slice(0, 5));

function ledgerLink(summary: Api.Project.Summary) {
  return {
    name: 'records_ledger',
    query: {
      project_id: summary.project_id || 0,
      status: OPEN_STATUSES
    }
  };
}
</script>

<template>
  <section class="project-radar card">
    <header class="project-radar__head">
      <div class="project-radar__heading">
        <span class="project-radar__icon"><SvgIcon icon="mdi:radar" /></span>
        <div>
          <h2>项目风险</h2>
          <p>全部可见项目 · 不随个人范围切换</p>
        </div>
      </div>
      <RouterLink :to="{ name: 'records_projects' }">
        全部项目
        <SvgIcon icon="mdi:arrow-top-right" />
      </RouterLink>
    </header>

    <div v-if="error" class="project-radar__empty project-radar__empty--error">
      <span><SvgIcon icon="mdi:cloud-alert-outline" /></span>
      <div class="min-w-0">
        <strong>项目风险加载失败</strong>
        <p>稍后重试，或打开项目页查看。</p>
      </div>
      <NButton size="tiny" secondary @click="emit('retry')">重试</NButton>
    </div>

    <div v-else-if="projects.length" class="project-radar__list">
      <RouterLink
        v-for="project in projects"
        :key="project.project_id || 'unassigned'"
        class="project-radar__row"
        :to="ledgerLink(project)"
      >
        <span
          class="project-radar__mark"
          :class="{
            'is-danger': project.overdue,
            'is-warn': !project.overdue && project.stale
          }"
        />
        <span class="project-radar__body">
          <span class="project-radar__top">
            <strong>{{ project.name }}</strong>
            <span class="project-radar__open">{{ openCount(project) }} 待办</span>
          </span>
          <span class="project-radar__meta">
            <span>{{ project.dept_name || '未归属部门' }}</span>
            <span v-if="project.overdue" class="is-danger">{{ project.overdue }} 超期</span>
            <span v-if="project.stale" class="is-warn">{{ project.stale }} 停滞</span>
            <span class="project-radar__completion">闭环 {{ completionPercent(project) }}%</span>
          </span>
          <span
            class="project-radar__progress"
            role="progressbar"
            :aria-label="`${project.name} 闭环进度`"
            :aria-valuenow="completionPercent(project)"
            aria-valuemin="0"
            aria-valuemax="100"
          >
            <i :style="{ width: `${completionPercent(project)}%` }" />
          </span>
        </span>
        <SvgIcon class="project-radar__arrow" icon="mdi:chevron-right" />
      </RouterLink>
    </div>

    <div v-else class="project-radar__empty">
      <span><SvgIcon icon="mdi:shield-check-outline" /></span>
      <div>
        <strong>没有风险项目</strong>
        <p>当前项目没有超期或 {{ STALE_DAYS }} 天未更新的记录。</p>
      </div>
    </div>
  </section>
</template>

<style scoped>
.project-radar {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: var(--th-wb-card-shadow);
}

.project-radar__head {
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--th-line);
  padding: 15px 16px;
  background: linear-gradient(180deg, color-mix(in srgb, var(--th-sunken) 34%, transparent), transparent);
}

.project-radar__heading {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 9px;
}

.project-radar__icon {
  display: grid;
  width: 34px;
  height: 34px;
  flex: none;
  place-items: center;
  border: 1px solid var(--th-wb-accent-line);
  border-radius: 9px;
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
  font-size: 16px;
}

.project-radar h2 {
  margin: 0;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 680;
  line-height: 20px;
}

.project-radar p {
  margin: 1px 0 0;
  color: var(--th-muted);
  font-size: 11px;
}

.project-radar__head > a {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 2px;
  color: var(--th-muted);
  font-size: 11px;
  text-decoration: none;
}

.project-radar__head > a:hover {
  color: rgb(var(--primary-color));
}

.project-radar__row {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--th-line);
  padding: 12px 13px 12px 15px;
  text-decoration: none;
  transition: background-color 0.16s ease;
}

.project-radar__row:last-child {
  border-bottom: 0;
}

.project-radar__row:hover {
  background: var(--th-sunken);
}

.project-radar__mark {
  width: 3px;
  height: 38px;
  flex: none;
  border-radius: 999px;
  background: rgb(var(--primary-color));
}

.project-radar__mark.is-danger {
  background: var(--th-danger);
}

.project-radar__mark.is-warn {
  background: var(--th-warn);
}

.project-radar__body {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
  gap: 4px;
}

.project-radar__top {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.project-radar__top strong {
  overflow: hidden;
  color: var(--th-ink);
  font-size: 13px;
  font-weight: 620;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-radar__open {
  flex: none;
  color: var(--th-muted);
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}

.project-radar__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 8px;
  color: var(--th-muted);
  font-size: 10.5px;
}

.project-radar__meta > span {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}

.project-radar__meta .is-danger {
  color: var(--th-danger);
}

.project-radar__meta .is-warn {
  color: var(--th-warn);
}

.project-radar__completion {
  margin-left: auto;
}

.project-radar__progress {
  display: block;
  overflow: hidden;
  height: 3px;
  border-radius: 999px;
  background: var(--th-sunken);
}

.project-radar__progress i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: color-mix(in srgb, rgb(var(--primary-color)) 55%, var(--th-line-strong));
}

.project-radar__arrow {
  flex: none;
  color: var(--th-line-strong);
  font-size: 15px;
}

.project-radar__empty {
  display: flex;
  flex: 1;
  min-height: 128px;
  align-items: center;
  justify-content: center;
  gap: 11px;
  padding: 22px 18px;
}

.project-radar__empty > span {
  display: grid;
  width: 38px;
  height: 38px;
  flex: none;
  place-items: center;
  border-radius: 12px;
  color: var(--th-ok);
  background: var(--th-ok-soft);
  font-size: 21px;
}

.project-radar__empty--error > span {
  color: var(--th-danger);
  background: var(--th-danger-soft);
}

.project-radar__empty--error > div {
  flex: 1;
}

.project-radar__empty strong {
  display: block;
  color: var(--th-ink);
  font-size: 12px;
  font-weight: 620;
}

.project-radar__empty p {
  margin: 2px 0 0;
  color: var(--th-muted);
  font-size: 11px;
}
</style>
