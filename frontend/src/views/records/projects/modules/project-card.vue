<script setup lang="ts">
import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { useRouter } from 'vue-router';
import { OPEN_STATUSES } from '@/constants/business';
import { closedCount, closedRatio, openCount, riskOf } from './project-metrics';
import { projectStatusLabel, projectStatusOf } from './project-status';

defineOptions({
  name: 'ProjectCard'
});

const props = defineProps<{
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
const archived = computed(() => projectStatusOf(props.project?.status) === 'archived');
const isGhost = computed(() => !props.project);

const progressStatus = computed<'default' | 'success' | 'warning' | 'error'>(() => {
  if (risk.value === 'danger') return 'error';
  if (risk.value === 'warn') return 'warning';
  if (risk.value === 'done') return 'success';

  return 'default';
});

const recordsLink = computed(() => ({
  name: 'records_ledger',
  query: {
    project_id: props.project?.id ?? 0,
    ...(open.value > 0 ? { status: OPEN_STATUSES } : {})
  }
}));

const description = computed(() => {
  if (props.project?.description) return props.project.description;
  if (isGhost.value) return '这些记录还没有归属项目，整理后可以按项目跟踪进展。';

  return '暂无项目描述，可以通过更多操作补充背景和目标。';
});

const healthLabel = computed(() => {
  if (archived.value) return '项目已归档';
  if (risk.value === 'idle') return '等待录入';
  if (risk.value === 'done') return '已全部结束';

  return '推进正常';
});

const healthIcon = computed(() => {
  if (archived.value) return 'mdi:archive-outline';
  if (risk.value === 'idle') return 'mdi:folder-open-outline';
  if (risk.value === 'done') return 'mdi:check-decagram-outline';

  return 'mdi:pulse';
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
  <NCard
    size="small"
    hoverable
    tag="article"
    class="project-card"
    :class="{ 'opacity-70': archived, 'border-dashed': isGhost }"
  >
    <div class="flex items-start gap-3">
      <span class="grid h-9 w-9 flex-none place-items-center rd-full bg-primary/10 text-primary">
        <SvgIcon class="text-18px" :icon="isGhost ? 'mdi:folder-question-outline' : 'mdi:folder-outline'" />
      </span>

      <div class="min-w-0 flex-1">
        <div class="flex min-w-0 flex-wrap items-center gap-2">
          <RouterLink
            class="min-w-0 truncate text-15px leading-22px font-600 text-ink hover:text-primary"
            :to="recordsLink"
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
          <NTag v-else size="small" round type="warning" :bordered="false">未归类</NTag>
        </div>
        <div class="mt-1 flex min-w-0 items-center gap-1 text-12px text-muted">
          <SvgIcon class="text-14px" icon="mdi:account-outline" />
          <span class="truncate">{{ project?.owner?.display_name ?? '暂无负责人' }}</span>
          <span>·</span>
          <span class="truncate">{{ project?.dept_name ?? summary.dept_name ?? '未归属部门' }}</span>
        </div>
      </div>

      <NDropdown
        v-if="project && menuOptions.length"
        :options="menuOptions"
        trigger="click"
        @select="handleMenu"
      >
        <NButton size="tiny" quaternary circle title="更多项目操作" aria-label="更多项目操作">
          <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
        </NButton>
      </NDropdown>
    </div>

    <p class="mt-3 line-clamp-1 text-12px leading-18px text-muted" :title="description">{{ description }}</p>

    <div class="mt-2 flex min-h-22px flex-wrap items-center gap-1.5">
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
        <template #icon><SvgIcon :icon="healthIcon" /></template>
        {{ healthLabel }}
      </NTag>
    </div>

    <NGrid class="mt-3 border-t border-line pt-3" :cols="3" :x-gap="12">
      <NGridItem>
        <NStatistic label="未闭环" :value="open" tabular-nums />
      </NGridItem>
      <NGridItem>
        <NStatistic label="已结束" :value="closed" tabular-nums />
      </NGridItem>
      <NGridItem>
        <NStatistic label="全部记录" :value="summary.total" tabular-nums />
      </NGridItem>
    </NGrid>

    <div class="mt-3">
      <div class="mb-1.5 flex items-center justify-between text-12px text-muted">
        <span>{{ summary.total ? '闭环进度' : '还没有记录' }}</span>
        <span class="tabular-nums">{{ ratio }}%</span>
      </div>
      <NProgress :percentage="ratio" :status="progressStatus" :show-indicator="false" :height="6" />
    </div>

    <footer class="project-card__footer mt-4 flex items-center gap-2">
      <NButton size="tiny" type="primary" secondary @click="openRecords">
        <template #icon>
          <SvgIcon :icon="isGhost ? 'mdi:table' : open ? 'mdi:format-list-checks' : 'mdi:format-list-bulleted'" />
        </template>
        {{ isGhost ? '去台账整理' : open ? '处理未闭环' : '查看记录' }}
      </NButton>

      <NButton v-if="project && canEdit" size="tiny" quaternary @click="emit('edit')">
        <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
        编辑
      </NButton>
      <span class="ml-auto text-12px text-muted">{{ open ? `${open} 条待推进` : '当前无待办' }}</span>
    </footer>
  </NCard>
</template>
