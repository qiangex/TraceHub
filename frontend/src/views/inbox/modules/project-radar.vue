<script setup lang="ts">
import { computed } from 'vue';
import { OPEN_STATUSES } from '@/constants/business';
import { attentionProjects, openCount } from './workbench-meta';

defineOptions({
  name: 'ProjectRadar'
});

const props = defineProps<{
  summaries: Api.Project.Summary[];
}>();

const projects = computed(() => attentionProjects(props.summaries).slice(0, 5));

function ledgerLink(summary: Api.Project.Summary) {
  return {
    name: 'records_ledger',
    query: {
      ...(summary.project_id ? { project_id: summary.project_id } : {}),
      status: OPEN_STATUSES
    }
  };
}
</script>

<template>
  <section class="project-radar card">
    <header class="project-radar__head">
      <div>
        <span class="project-radar__icon"><SvgIcon icon="mdi:radar" /></span>
        <div>
          <h2>项目风险雷达</h2>
          <p>先看阻力最大的项目</p>
        </div>
      </div>
      <RouterLink :to="{ name: 'records_projects' }">
        全部项目
        <SvgIcon icon="mdi:arrow-top-right" />
      </RouterLink>
    </header>

    <div v-if="projects.length" class="project-radar__list">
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
        <span class="project-radar__identity">
          <strong>{{ project.name }}</strong>
          <small>{{ project.dept_name || '未归属部门' }}</small>
        </span>
        <span class="project-radar__count">
          <strong>{{ openCount(project) }}</strong>
          <small>未闭环</small>
        </span>
        <span class="project-radar__signals">
          <span v-if="project.overdue" class="is-danger">超期 {{ project.overdue }}</span>
          <span v-if="project.stale" class="is-warn">停滞 {{ project.stale }}</span>
          <span v-if="!project.overdue && !project.stale" class="is-steady">推进中</span>
        </span>
        <SvgIcon class="project-radar__arrow" icon="mdi:chevron-right" />
      </RouterLink>
    </div>

    <div v-else class="project-radar__empty">
      <SvgIcon icon="mdi:check-decagram-outline" />
      当前没有未闭环项目
    </div>
  </section>
</template>

<style scoped>
.project-radar {
  overflow: hidden;
}

.project-radar__head {
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--th-line);
  padding: 13px 14px;
}

.project-radar__head > div {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 9px;
}

.project-radar__icon {
  display: grid;
  width: 29px;
  height: 29px;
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
  font-size: 13px;
  font-weight: 680;
}

.project-radar p {
  margin: 1px 0 0;
  color: var(--th-muted);
  font-size: 10px;
}

.project-radar__head > a {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 2px;
  color: var(--th-muted);
  font-size: 10px;
  text-decoration: none;
}

.project-radar__head > a:hover {
  color: rgb(var(--primary-color));
}

.project-radar__row {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 9px;
  border-bottom: 1px solid var(--th-line);
  padding: 11px 12px 11px 14px;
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
  height: 30px;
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

.project-radar__identity {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
}

.project-radar__identity strong {
  overflow: hidden;
  color: var(--th-ink);
  font-size: 12px;
  font-weight: 620;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-radar__identity small {
  overflow: hidden;
  margin-top: 1px;
  color: var(--th-muted);
  font-size: 9.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-radar__count {
  display: flex;
  flex: none;
  flex-direction: column;
  align-items: flex-end;
}

.project-radar__count strong {
  color: var(--th-ink);
  font-size: 14px;
  line-height: 18px;
  font-variant-numeric: tabular-nums;
}

.project-radar__count small {
  color: var(--th-muted);
  font-size: 9px;
  line-height: 13px;
}

.project-radar__signals {
  display: flex;
  width: 76px;
  flex: none;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 3px;
  font-size: 9px;
  line-height: 16px;
}

.project-radar__signals span {
  border-radius: 999px;
  padding: 0 5px;
}

.project-radar__signals .is-danger {
  color: var(--th-danger);
  background: var(--th-danger-soft);
}

.project-radar__signals .is-warn {
  color: var(--th-warn);
  background: var(--th-warn-soft);
}

.project-radar__signals .is-steady {
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
}

.project-radar__arrow {
  flex: none;
  color: var(--th-line-strong);
  font-size: 15px;
}

.project-radar__empty {
  display: flex;
  min-height: 150px;
  align-items: center;
  justify-content: center;
  gap: 6px;
  color: var(--th-muted);
  font-size: 11px;
}

@media (max-width: 520px) {
  .project-radar__signals {
    display: none;
  }
}
</style>
