<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_OPEN_STATUSES } from '@/constants/item';
import { completionPercent, openCount } from '@/utils/project';
import { STALE_DAYS, attentionProjects } from '../modules/workbench-meta';

defineOptions({
  name: 'InboxProjectRadar'
});

const props = defineProps<{
  summaries: Api.Project.Summary[];
  error: boolean;
}>();

const emit = defineEmits<{ retry: [] }>();

const projects = computed(() => attentionProjects(props.summaries).slice(0, 5));

function ledgerLink(summary: Api.Project.Summary) {
  return {
    name: 'ledger_items',
    query: {
      project_id: summary.project_id || 0,
      status: ITEM_OPEN_STATUSES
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
      <RouterLink :to="{ name: 'ledger_projects' }">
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

