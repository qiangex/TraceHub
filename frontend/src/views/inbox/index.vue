<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import dayjs from 'dayjs';
import { useLoading } from '@sa/hooks';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchProjectSummary, fetchReminders } from '@/service/api';
import ActionQueue from './modules/action-queue.vue';
import ProjectRadar from './modules/project-radar.vue';
import WorkbenchBrief from './modules/workbench-brief.vue';
import WorkbenchLinks from './modules/workbench-links.vue';
import type { QueueKind } from './modules/workbench-meta';
import '@/views/inbox/modules/workbench-theme.css';

/**
 * 今日行动：把散在项目里的需求、整改和待跟进，收束成今天能推进的动作。
 *
 * 技术路由仍叫 inbox，菜单权限和外部链接保持稳定；页面只负责"分诊与出发"，
 * 具体修改仍在台账、看板或详情页完成。
 */
const router = useRouter();
const { loading, startLoading, endLoading } = useLoading();
const {
  loading: scopeLoading,
  startLoading: startScopeLoading,
  endLoading: endScopeLoading,
} = useLoading();

const scope = ref<'mine' | 'all'>('mine');
const activeKind = ref<QueueKind>('all');
const projectSummaries = ref<Api.Project.Summary[]>([]);
const reminders = ref<Api.Reminder.List>({
  summary: { total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 },
  items: [],
});

const scopeLabel = computed(() => (scope.value === 'mine' ? '我负责的' : '全部同事'));
const scopeHint = computed(() =>
  scope.value === 'mine' ? '只看我负责的未闭环记录' : '看全部同事的未闭环记录',
);
const todayParts = computed(() => {
  const today = dayjs();
  const weekday = ['日', '一', '二', '三', '四', '五', '六'][today.day()];

  return {
    month: `${today.month() + 1} 月`,
    day: today.format('DD'),
    weekday: `周${weekday}`,
  };
});

async function loadReminders() {
  const { data } = await fetchReminders(scope.value);

  if (data) reminders.value = data;
}

async function load() {
  startLoading();
  try {
    const [reminderRes, projectRes] = await Promise.all([
      fetchReminders(scope.value),
      fetchProjectSummary(),
    ]);

    if (reminderRes.data) reminders.value = reminderRes.data;
    projectSummaries.value = projectRes.data ?? [];
  } finally {
    endLoading();
  }
}

async function changeScope(value: 'mine' | 'all') {
  if (scope.value === value) return;

  scope.value = value;
  activeKind.value = 'all';
  startScopeLoading();
  try {
    await loadReminders();
  } finally {
    endScopeLoading();
  }
}

async function focusQueue() {
  await nextTick();
  document
    .getElementById('workbench-queue')
    ?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function selectKind(kind: Api.Reminder.Kind) {
  activeKind.value = kind;
  focusQueue();
}

function openItem(item: Api.Item.ListItem) {
  router.push({ name: 'item', params: { id: item.id } });
}

onMounted(load);
itemChangedBus.on(load);
onUnmounted(() => itemChangedBus.off(load));
</script>

<template>
  <div class="th-workbench flex flex-col gap-14px">
    <PageHeader>
      <template #left>
        <NRadioGroup :value="scope" size="small" @update:value="changeScope">
          <NRadioButton value="mine">我的关注</NRadioButton>
          <NRadioButton value="all">全部关注</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">{{ scopeHint }}</span>
        <NSpin v-if="scopeLoading" :size="12" />
      </template>
    </PageHeader>

    <NSpin :show="loading">
      <div class="workbench-stack">
        <WorkbenchBrief
          :active-kind="activeKind"
          :date="todayParts"
          :summary="reminders.summary"
          :scope-label="scopeLabel"
          @select-kind="selectKind"
        />

        <div class="workbench-body">
          <ActionQueue
            v-model:active-kind="activeKind"
            :items="reminders.items"
            :summary="reminders.summary"
            :loading="scopeLoading"
            @open="openItem"
          />

          <aside class="workbench-rail">
            <ProjectRadar :summaries="projectSummaries" />
            <WorkbenchLinks />
          </aside>
        </div>
      </div>
    </NSpin>
  </div>
</template>

<style scoped>
.workbench-stack {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.workbench-body {
  display: grid;
  grid-template-columns: minmax(0, 1.9fr) minmax(300px, 0.82fr);
  align-items: start;
  gap: 14px;
}

.workbench-rail {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 14px;
}

@media (max-width: 1080px) {
  .workbench-body {
    grid-template-columns: 1fr;
  }
}
</style>
