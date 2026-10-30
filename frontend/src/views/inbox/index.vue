<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import { useRouter } from 'vue-router';
import dayjs from 'dayjs';
import { useBoolean, useLoading } from '@sa/hooks';
import { OPEN_STATUSES } from '@/constants/business';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchOverview, fetchProjectSummary, fetchReminders, fetchTrend } from '@/service/api';
import ActionQueue from './modules/action-queue.vue';
import ProjectRadar from './modules/project-radar.vue';
import WorkbenchHero from './modules/workbench-hero.vue';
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
const { bool: formVisible, setTrue: openForm } = useBoolean();
const { loading, startLoading, endLoading } = useLoading();
const { loading: scopeLoading, startLoading: startScopeLoading, endLoading: endScopeLoading } = useLoading();

const scope = ref<'mine' | 'all'>('mine');
const activeKind = ref<QueueKind>('all');
const overview = ref<Api.Stats.Overview | null>(null);
const trend = ref<Api.Stats.TrendPoint[]>([]);
const projectSummaries = ref<Api.Project.Summary[]>([]);
const reminders = ref<Api.Reminder.List>({
  summary: { total: 0, overdue: 0, due_today: 0, due_soon: 0, stale: 0 },
  items: []
});

const scopeLabel = computed(() => (scope.value === 'mine' ? '我负责的' : '全部同事'));
const todayLabel = computed(() => {
  const today = dayjs();
  const weekday = ['日', '一', '二', '三', '四', '五', '六'][today.day()];

  return `${today.format('M 月 D 日')} · 周${weekday}`;
});

const ledgerLink = computed(() => ({
  name: 'records_ledger',
  query: { status: OPEN_STATUSES }
}));

async function loadReminders() {
  const { data } = await fetchReminders(scope.value);

  if (data) reminders.value = data;
}

async function load() {
  startLoading();
  try {
    const [overviewRes, reminderRes, trendRes, projectRes] = await Promise.all([
      fetchOverview(),
      fetchReminders(scope.value),
      fetchTrend(7),
      fetchProjectSummary()
    ]);

    overview.value = overviewRes.data;
    if (reminderRes.data) reminders.value = reminderRes.data;
    trend.value = trendRes.data ?? [];
    projectSummaries.value = projectRes.data ?? [];
  } finally {
    endLoading();
  }
}

async function changeScope(value: 'mine' | 'all') {
  if (scope.value === value) return;

  scope.value = value;
  startScopeLoading();
  try {
    await loadReminders();
  } finally {
    endScopeLoading();
  }
}

function focusQueue() {
  document.getElementById('workbench-queue')?.scrollIntoView({ behavior: 'smooth', block: 'start' });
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
        <span class="text-11px text-muted">{{ todayLabel }} · {{ scopeLabel }}</span>
        <NSpin v-if="scopeLoading" :size="12" />
      </template>

      <template #actions>
        <NButton size="small" secondary @click="router.push(ledgerLink)">
          <template #icon><SvgIcon icon="mdi:notebook-edit-outline" /></template>
          记录台账
        </NButton>
        <NButton size="small" type="primary" @click="openForm">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <NSpin :show="loading">
      <div class="flex flex-col gap-14px">
        <WorkbenchHero
          :summary="reminders.summary"
          :overview="overview"
          :trend="trend"
          :scope-label="scopeLabel"
          @focus-queue="focusQueue"
        />

        <div class="workbench-grid">
          <ActionQueue
            v-model:active-kind="activeKind"
            :items="reminders.items"
            :summary="reminders.summary"
            :loading="scopeLoading"
            :scope-label="scopeLabel"
            @open="openItem"
          />

          <aside class="workbench-side">
            <ProjectRadar :summaries="projectSummaries" />
            <WorkbenchLinks />
          </aside>
        </div>
      </div>
    </NSpin>

    <ItemFormDialog v-model:visible="formVisible" @saved="load" />
  </div>
</template>

<style scoped>
.workbench-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.75fr) minmax(280px, 0.82fr);
  align-items: start;
  gap: 14px;
}

.workbench-side {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 14px;
}

@media (max-width: 980px) {
  .workbench-grid {
    grid-template-columns: 1fr;
  }

  .workbench-side {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 0.72fr);
  }
}

@media (max-width: 640px) {
  .workbench-side {
    display: flex;
  }
}
</style>
