<script setup lang="ts">
import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { useRouter } from 'vue-router';
import { OPEN_STATUSES } from '@/constants/business';
import { closedCount, closedRatio, openCount, riskOf, statusSlices } from './project-metrics';
import { projectStatusLabel, projectStatusOf } from './project-status';

defineOptions({
  name: 'ProjectCompactCell'
});

const props = defineProps<{
  kind: 'project' | 'owner' | 'progress' | 'risk' | 'actions';
  summary: Api.Project.Summary;
  project: Api.Project.ListItem | null;
}>();

const emit = defineEmits<{
  edit: [];
  toggleStatus: [];
  remove: [];
}>();

const router = useRouter();

const risk = computed(() => riskOf(props.summary));
const open = computed(() => openCount(props.summary));
const closed = computed(() => closedCount(props.summary));
const ratio = computed(() => Math.round(closedRatio(props.summary) * 100));
const slices = computed(() => statusSlices(props.summary));
const archived = computed(() => projectStatusOf(props.project?.status) === 'archived');
const isGhost = computed(() => !props.project);

const recordsLink = computed(() => ({
  name: 'records_ledger',
  query: {
    ...(props.project ? { project_id: props.project.id } : {}),
    ...(open.value > 0 ? { status: OPEN_STATUSES } : {})
  }
}));

const health = computed(() => {
  if (archived.value) return { label: '项目已归档', icon: 'mdi:archive-outline' };
  if (risk.value === 'idle') return { label: '等待录入', icon: 'mdi:folder-open-outline' };
  if (risk.value === 'done') return { label: '已全部结束', icon: 'mdi:check-decagram-outline' };

  return { label: '推进正常', icon: 'mdi:pulse' };
});

const menuOptions = computed<DropdownOption[]>(() => [
  {
    label: archived.value ? '恢复项目' : '归档项目',
    key: 'toggleStatus'
  },
  {
    label: '删除项目',
    key: 'remove'
  }
]);

function handleMenu(key: string | number) {
  if (key === 'toggleStatus') emit('toggleStatus');
  if (key === 'remove') emit('remove');
}

function openRecords() {
  void router.push(recordsLink.value);
}
</script>

<template>
  <div v-if="kind === 'project'" class="flex min-w-0 items-center gap-2 text-left">
    <span class="grid h-26px w-26px flex-none place-items-center border border-primary/15 rd-7px bg-primary/5 text-14px text-primary">
      <SvgIcon :icon="isGhost ? 'mdi:folder-question-outline' : 'mdi:folder-outline'" />
    </span>
    <div class="min-w-0">
      <div class="flex min-w-0 items-center gap-1.5">
        <RouterLink class="min-w-0 truncate text-14px leading-5 font-600 text-ink hover:text-primary" :to="recordsLink">
          {{ summary.name }}
        </RouterLink>
        <NTag
          v-if="project"
          size="small"
          round
          :bordered="false"
          :type="archived ? 'default' : 'success'"
        >
          {{ projectStatusLabel(project.status) }}
        </NTag>
      </div>
      <span class="block truncate text-12px leading-4 text-muted">
        {{ project?.dept_name ?? summary.dept_name ?? '未归属部门' }}
      </span>
    </div>
  </div>

  <span v-else-if="kind === 'owner'" class="text-ink-soft whitespace-nowrap">
    {{ project?.owner?.display_name ?? '暂无负责人' }}
  </span>

  <div v-else-if="kind === 'progress'" class="min-w-0 text-center">
    <div class="flex items-baseline gap-1 whitespace-nowrap">
      <strong class="text-14px leading-18px font-700 text-ink tabular-nums">{{ open }}</strong>
      <span class="text-12px text-muted">/ {{ summary.total }} 条未闭环</span>
      <em class="ml-auto text-12px not-italic text-muted tabular-nums">{{ ratio }}% 闭环</em>
    </div>
    <div
      class="mt-1.5 flex h-1 overflow-hidden gap-0.5 rd-full bg-line"
      :title="`已结束 ${closed} / 共 ${summary.total} 条`"
    >
      <span
        v-for="slice in slices"
        :key="slice.status"
        class="min-w-2px flex-basis-0"
        :style="{ flexGrow: slice.count, background: slice.color }"
      />
    </div>
  </div>

  <div v-else-if="kind === 'risk'" class="flex flex-wrap items-center justify-center gap-1">
    <NTag v-if="summary.overdue" size="small" type="error" round :bordered="false">
      <template #icon><SvgIcon icon="mdi:alert-circle-outline" /></template>
      超期 {{ summary.overdue }}
    </NTag>
    <NTag v-if="summary.stale" size="small" type="warning" round :bordered="false">
      <template #icon><SvgIcon icon="mdi:clock-alert-outline" /></template>
      停滞 {{ summary.stale }}
    </NTag>
    <NTag
      v-if="!summary.overdue && !summary.stale"
      size="small"
      round
      :bordered="false"
      :type="risk === 'steady' || risk === 'done' ? 'success' : 'default'"
    >
      <template #icon><SvgIcon :icon="health.icon" /></template>
      {{ health.label }}
    </NTag>
  </div>

  <div v-else class="flex items-center justify-center gap-0.5">
    <NButton size="small" text type="primary" @click="openRecords">
      <template #icon>
        <SvgIcon :icon="isGhost ? 'mdi:table' : open ? 'mdi:format-list-checks' : 'mdi:format-list-bulleted'" />
      </template>
      {{ isGhost ? '整理' : '记录' }}
    </NButton>

    <NButton
      v-if="project"
      size="small"
      text
      title="编辑项目"
      aria-label="编辑项目"
      @click="emit('edit')"
    >
      <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
      编辑
    </NButton>

    <NDropdown v-if="project" :options="menuOptions" trigger="click" @select="handleMenu">
      <NButton size="small" text title="更多项目操作" aria-label="更多项目操作">
        <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
        更多
      </NButton>
    </NDropdown>
  </div>
</template>
