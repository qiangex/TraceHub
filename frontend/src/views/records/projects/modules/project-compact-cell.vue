<script setup lang="ts">
import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { useRouter } from 'vue-router';
import { OPEN_STATUSES } from '@/constants/business';
import { formatDate, formatDateTime } from '@/utils/common';
import { closedCount, closedRatio, openCount, riskOf, statusSlices } from './project-metrics';
import { projectStatusLabel, projectStatusOf } from './project-status';

defineOptions({
  name: 'ProjectCompactCell'
});

const props = defineProps<{
  kind: 'project' | 'owner' | 'created' | 'progress' | 'risk' | 'actions';
  summary: Api.Project.Summary;
  project: Api.Project.ListItem | null;
  canEdit: boolean;
  canRemove: boolean;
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
const projectTitle = computed(() => {
  const description = props.project?.description?.trim();

  return description ? `${props.summary.name}\n${description}` : props.summary.name;
});
const createdAt = computed(() => formatDate(props.project?.created_at, ''));
const createdAtTitle = computed(() =>
  props.project?.created_at ? `创建于 ${formatDateTime(props.project.created_at)}` : '项目主数据缺失，无法显示创建时间'
);

const recordsLink = computed(() => ({
  name: 'records_ledger',
  query: {
    project_id: props.project?.id ?? 0,
    ...(open.value > 0 ? { status: OPEN_STATUSES } : {})
  }
}));

const health = computed(() => {
  if (archived.value) return { label: '项目已归档', icon: 'mdi:archive-outline' };
  if (risk.value === 'idle') return { label: '等待录入', icon: 'mdi:folder-open-outline' };
  if (risk.value === 'done') return { label: '已全部结束', icon: 'mdi:check-decagram-outline' };

  return { label: '推进正常', icon: 'mdi:pulse' };
});

const riskBadges = computed(() => {
  const badges: Array<{ key: string; label: string; title: string; type: 'error' | 'warning'; icon: string }> = [];

  if (props.summary.overdue) {
    badges.push({
      key: 'overdue',
      label: `超期 ${props.summary.overdue}`,
      title: `超期 ${props.summary.overdue} 条`,
      type: 'error',
      icon: 'mdi:alert-circle-outline'
    });
  }

  if (props.summary.stale) {
    badges.push({
      key: 'stale',
      label: `停滞 ${props.summary.stale}`,
      title: `停滞 ${props.summary.stale} 条（超过 14 天没有更新）`,
      type: 'warning',
      icon: 'mdi:clock-alert-outline'
    });
  }

  return badges;
});
const primaryRisk = computed(() => riskBadges.value[0] ?? null);
const extraRiskCount = computed(() => Math.max(0, riskBadges.value.length - 1));
const riskTitle = computed(() => {
  if (riskBadges.value.length) return riskBadges.value.map(badge => badge.title).join('；');
  if (archived.value) return '项目已归档，当前没有超期或停滞记录';

  return health.value.label;
});
const progressTitle = computed(() => {
  const slicesText = slices.value.map(slice => `${slice.label} ${slice.count} 条`).join('、');

  return `已结束 ${closed.value} / 共 ${props.summary.total} 条${slicesText ? `；${slicesText}` : ''}`;
});

const menuOptions = computed<DropdownOption[]>(() => {
  const options: DropdownOption[] = [];

  if (props.canEdit) {
    options.push({
      label: archived.value ? '恢复项目' : '归档项目',
      key: 'toggleStatus'
    });
  }

  if (props.canRemove) {
    options.push({
      label: '删除项目',
      key: 'remove'
    });
  }

  return options;
});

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
        <RouterLink
          class="min-w-0 truncate text-14px leading-5 font-600 text-ink hover:text-primary"
          :to="recordsLink"
          :title="projectTitle"
        >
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
      <span
        class="block truncate text-12px leading-4 text-muted"
        :title="project?.dept_name ?? summary.dept_name ?? '未归属部门'"
      >
        {{ project?.dept_name ?? summary.dept_name ?? '未归属部门' }}
      </span>
    </div>
  </div>

  <span
    v-else-if="kind === 'owner'"
    class="text-ink-soft whitespace-nowrap"
    :title="project?.owner?.display_name ?? '暂无负责人'"
  >
    {{ project?.owner?.display_name ?? '暂无负责人' }}
  </span>

  <span
    v-else-if="kind === 'created'"
    class="text-12px tabular-nums whitespace-nowrap text-muted"
    :title="createdAtTitle"
  >
    {{ createdAt || '—' }}
  </span>

  <div v-else-if="kind === 'progress'" class="min-w-0 text-center" :title="progressTitle">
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
        :title="`${slice.label} ${slice.count} 条`"
        :aria-label="`${slice.label} ${slice.count} 条`"
      />
    </div>
  </div>

  <div
    v-else-if="kind === 'risk'"
    class="flex min-w-0 items-center justify-center gap-1 whitespace-nowrap"
    :title="riskTitle"
  >
    <template v-if="primaryRisk">
      <NTag size="small" round :bordered="false" :type="primaryRisk.type">
        <template #icon><SvgIcon :icon="primaryRisk.icon" /></template>
        {{ primaryRisk.label }}
      </NTag>
      <span v-if="extraRiskCount" class="text-12px tabular-nums text-muted">+{{ extraRiskCount }}</span>
    </template>
    <span v-else-if="archived" class="text-12px text-muted">—</span>
    <NTag
      v-else
      size="small"
      round
      :bordered="false"
      :type="risk === 'steady' || risk === 'done' ? 'success' : 'default'"
    >
      <template #icon><SvgIcon :icon="health.icon" /></template>
      {{ health.label }}
    </NTag>
  </div>

  <div v-else class="flex items-center justify-center gap-2">
    <NButton size="tiny" quaternary title="查看并整理项目记录" @click="openRecords">
      <template #icon>
        <SvgIcon :icon="isGhost ? 'mdi:table' : open ? 'mdi:format-list-checks' : 'mdi:format-list-bulleted'" />
      </template>
      {{ isGhost ? '整理' : '记录' }}
    </NButton>

    <NButton
      v-if="project && canEdit"
      size="tiny"
      quaternary
      title="编辑项目"
      aria-label="编辑项目"
      @click="emit('edit')"
    >
      <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
      编辑
    </NButton>

    <NDropdown v-if="project && menuOptions.length" :options="menuOptions" trigger="click" @select="handleMenu">
      <NButton size="tiny" quaternary title="更多项目操作" aria-label="更多项目操作">
        <template #icon><SvgIcon icon="mdi:cog-outline" /></template>
        更多
      </NButton>
    </NDropdown>
  </div>
</template>
