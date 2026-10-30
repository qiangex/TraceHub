<script setup lang="ts">
import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { useRouter } from 'vue-router';
import { OPEN_STATUSES } from '@/constants/business';
import { RISK_META, openCount, openRatio, riskOf, statusSlices } from './project-metrics';
import { projectStatusLabel, projectStatusOf } from './project-status';

defineOptions({
  name: 'ProjectCell'
});

const props = defineProps<{
  kind: 'project' | 'health' | 'risk' | 'actions';
  summary: Api.Project.Summary;
  project: Api.Project.ListItem | null;
}>();

const emit = defineEmits<{
  edit: [];
  toggleStatus: [];
  remove: [];
}>();

const router = useRouter();

const slices = computed(() => statusSlices(props.summary));
const risk = computed(() => RISK_META[riskOf(props.summary)]);
const open = computed(() => openCount(props.summary));
const ratio = computed(() => Math.round(openRatio(props.summary) * 100));
const archived = computed(() => projectStatusOf(props.project?.status) === 'archived');
const isGhost = computed(() => !props.project);
const normalStatusLabel = computed(() => {
  if (archived.value) return '项目已归档';
  if (risk.value.rank === 0) return '暂无记录';
  if (risk.value.rank === 1) return '已收口';

  return '运行正常';
});
const riskHint = computed(() => {
  if (archived.value) return '归档后不再跟进';
  if (risk.value.rank === 0) return '等待录入第一条记录';
  if (risk.value.rank === 1) return '全部记录已结束';

  return risk.value.label;
});

const allRecordsLink = computed(() => ({
  name: 'records_ledger',
  query: { project_id: props.project?.id }
}));
const openRecordsLink = computed(() => ({
  name: 'records_ledger',
  query: { project_id: props.project?.id, status: OPEN_STATUSES }
}));
const overdueRecordsLink = computed(() => ({
  name: 'records_ledger',
  query: { project_id: props.project?.id, view: 'overdue' }
}));

const menuOptions = computed<DropdownOption[]>(() => {
  return [
    {
      label: archived.value ? '恢复项目' : '归档项目',
      key: 'toggleStatus'
    },
    {
      label: '删除项目',
      key: 'remove'
    }
  ];
});

function handleMenu(key: string | number) {
  if (key === 'toggleStatus') emit('toggleStatus');
  if (key === 'remove') emit('remove');
}

function openRecords() {
  if (!props.project) {
    void router.push({ name: 'records_ledger' });
    return;
  }

  void router.push(open.value > 0 ? openRecordsLink.value : allRecordsLink.value);
}
</script>

<template>
  <div v-if="kind === 'project'" class="project-identity" :class="{ 'project-identity--ghost': isGhost }">
    <span class="project-identity__icon">
      <SvgIcon :icon="isGhost ? 'mdi:folder-question-outline' : 'mdi:folder-outline'" />
    </span>

    <div class="project-identity__body">
      <div class="project-identity__title">
        <span class="project-identity__name" :class="{ 'project-identity__name--ghost': isGhost }">
          {{ summary.name }}
        </span>
        <span v-if="project" class="project-status" :class="`project-status--${projectStatusOf(project.status)}`">
          {{ projectStatusLabel(project.status) }}
        </span>
      </div>

      <p class="project-identity__meta">
        <span>{{ project?.owner?.display_name ?? '暂无负责人' }}</span>
        <span class="project-identity__separator">·</span>
        <span>{{ project?.dept_name ?? summary.dept_name ?? '未归属部门' }}</span>
        <span class="project-identity__separator">·</span>
        <span>共 {{ summary.total }} 条记录</span>
      </p>

      <p v-if="project?.description" class="project-identity__description">
        {{ project.description }}
      </p>
      <p v-else-if="isGhost" class="project-identity__description">
        这些记录还没有归入项目，可在台账中逐条补充归属。
      </p>
    </div>
  </div>

  <div v-else-if="kind === 'health'" class="project-health">
    <div class="project-health__head">
      <RouterLink v-if="project" class="project-health__open" :to="openRecordsLink">
        <strong>{{ open }}</strong>
        <span>未闭环</span>
      </RouterLink>
      <span v-else class="project-health__open">
        <strong>{{ open }}</strong>
        <span>未闭环</span>
      </span>
      <span class="project-health__ratio">{{ ratio }}% 未完成</span>
    </div>

    <div class="project-health__track" :title="`未闭环 ${open} / 共 ${summary.total} 条`">
      <span
        v-for="slice in slices"
        :key="slice.status"
        :style="{ flexGrow: slice.count, background: slice.color }"
      />
    </div>

    <div class="project-health__legend">
      <span v-for="slice in slices" :key="slice.status">
        <i :style="{ background: slice.color }" />
        {{ slice.label }}
        <b>{{ slice.count }}</b>
      </span>
      <span v-if="!slices.length">还没有记录</span>
    </div>
  </div>

  <div v-else-if="kind === 'risk'" class="project-risk">
    <div class="project-risk__chips">
      <RouterLink v-if="summary.overdue" class="project-risk__chip project-risk__chip--danger" :to="overdueRecordsLink">
        <SvgIcon icon="mdi:alert-circle-outline" />
        超期 {{ summary.overdue }}
      </RouterLink>
      <span v-if="summary.stale" class="project-risk__chip project-risk__chip--warn">
        <SvgIcon icon="mdi:clock-alert-outline" />
        停滞 {{ summary.stale }}
      </span>
      <span
        v-if="!summary.overdue && !summary.stale"
        class="project-risk__chip"
        :class="
          archived || risk.rank === 0 ? 'project-risk__chip--muted' : 'project-risk__chip--steady'
        "
      >
        <SvgIcon
          :icon="
            archived
              ? 'mdi:archive-outline'
              : risk.rank === 0
                ? 'mdi:folder-open-outline'
                : 'mdi:check-decagram-outline'
          "
        />
        {{ normalStatusLabel }}
      </span>
    </div>
    <span class="project-risk__hint">{{ riskHint }}</span>
  </div>

  <div v-else class="project-actions">
    <template v-if="project">
      <NButton size="tiny" quaternary title="编辑项目" @click="emit('edit')">
        <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
        编辑
      </NButton>

      <NDropdown :options="menuOptions" trigger="click" @select="handleMenu">
        <NButton size="tiny" quaternary title="更多操作">
          <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
          更多
        </NButton>
      </NDropdown>

      <NButton size="tiny" quaternary title="查看记录" @click="openRecords">
        <template #icon><SvgIcon icon="mdi:format-list-bulleted" /></template>
        记录
      </NButton>
    </template>

    <NButton v-else size="tiny" quaternary title="去台账整理" @click="openRecords">
      <template #icon><SvgIcon icon="mdi:table" /></template>
      去台账整理
    </NButton>
  </div>
</template>

<style scoped>
.project-identity {
  display: flex;
  min-width: 0;
  align-items: flex-start;
  justify-content: center;
  gap: 11px;
  text-align: center;
}

.project-identity__icon {
  display: grid;
  width: 34px;
  height: 34px;
  flex: none;
  place-items: center;
  border: 1px solid color-mix(in srgb, rgb(var(--primary-color)) 13%, var(--th-line));
  border-radius: 10px;
  background: color-mix(in srgb, rgb(var(--primary-color)) 7%, var(--th-panel));
  color: rgb(var(--primary-color));
  font-size: 18px;
}

.project-identity--ghost .project-identity__icon {
  border-color: var(--th-line-strong);
  background: var(--th-sunken);
  color: var(--th-muted);
}

.project-identity__body {
  min-width: 0;
}

.project-identity__title {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 7px;
}

.project-identity__name {
  max-width: 100%;
  overflow: hidden;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
  line-height: 22px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.project-identity__name--ghost {
  color: var(--th-muted);
}

.project-status {
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  padding: 1px 7px;
  font-size: 10.5px;
  line-height: 17px;
  font-weight: 600;
}

.project-status--active {
  background: var(--th-ok-soft);
  color: var(--th-ok);
}

.project-status--archived {
  background: var(--th-sunken);
  color: var(--th-muted);
}

.project-identity__meta {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 3px 6px;
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 11.5px;
  line-height: 17px;
}

.project-identity__separator {
  color: var(--th-line-strong);
}

.project-identity__description {
  display: -webkit-box;
  margin: 5px 0 0;
  overflow: hidden;
  color: var(--th-ink-soft);
  font-size: 11.5px;
  line-height: 17px;
  text-align: center;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.project-health {
  min-width: 0;
}

.project-health__head {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 10px;
}

.project-health__open {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  color: var(--th-ink);
}

.project-health__open strong {
  font-size: 22px;
  font-weight: 650;
  line-height: 25px;
  font-variant-numeric: tabular-nums;
}

a.project-health__open:hover strong {
  color: rgb(var(--primary-color));
}

.project-health__open span,
.project-health__ratio {
  color: var(--th-muted);
  font-size: 10.5px;
}

.project-health__track {
  display: flex;
  height: 5px;
  margin-top: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--th-line);
  gap: 2px;
}

.project-health__track > span {
  min-width: 2px;
  flex-basis: 0;
}

.project-health__legend {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 3px 11px;
  margin-top: 8px;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 15px;
}

.project-health__legend span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.project-health__legend i {
  width: 5px;
  height: 5px;
  border-radius: 2px;
}

.project-health__legend b {
  color: var(--th-ink-soft);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.project-risk {
  min-width: 0;
  text-align: center;
}

.project-risk__chips {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 5px;
}

.project-risk__chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border-radius: 999px;
  padding: 1px 7px;
  font-size: 10.5px;
  line-height: 18px;
  font-weight: 550;
}

.project-risk__chip--danger {
  background: var(--th-danger-soft);
  color: var(--th-danger);
}

.project-risk__chip--warn {
  background: var(--th-warn-soft);
  color: var(--th-warn);
}

.project-risk__chip--steady {
  background: var(--th-ok-soft);
  color: var(--th-ok);
}

.project-risk__chip--muted {
  background: var(--th-sunken);
  color: var(--th-muted);
}

.project-risk__hint {
  display: block;
  margin-top: 4px;
  color: var(--th-muted);
  font-size: 10.5px;
}

.project-actions {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.project-actions :deep(.n-button) {
  padding-inline: 2px;
}

.project-actions :deep(.n-button__content) {
  gap: 2px;
}

</style>
