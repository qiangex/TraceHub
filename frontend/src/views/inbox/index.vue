<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue';
import dayjs from 'dayjs';
import { useLoading } from '@sa/hooks';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchProjectSummary } from '@/service/api';
import { useActionQueue } from '@/hooks/business/use-action-queue';
import '@/views/inbox/modules/workbench-theme.css';
import ActionQueue from './modules/action-queue.vue';
import ProjectRadar from './modules/project-radar.vue';
import WorkbenchBrief from './modules/workbench-brief.vue';
import WorkbenchLinks from './modules/workbench-links.vue';

/**
 * 今日行动：把散在项目里的需求、整改和待跟进，收束成今天能推进的动作。
 *
 * 技术路由仍叫 inbox，菜单权限和外部链接保持稳定；页面只负责"分诊与出发"，
 * 具体修改仍在台账、看板或详情页完成。
 */
const { scope, activeKind, page, pageSize, reminders, total, failed, loading, reload, changeScope, changeKind } =
  useActionQueue();
const { loading: projectsLoading, startLoading, endLoading } = useLoading();
const projectSummaries = ref<Api.Project.Summary[]>([]);
const projectsError = ref(false);
const drawerVisible = ref(false);
const selectedItemId = ref<number | null>(null);

const scopeLabel = computed(() => (scope.value === 'mine' ? '我负责的' : '全部可见'));
const scopeHint = computed(() =>
  scope.value === 'mine' ? '我负责的记录中需要提醒的事项' : '权限范围内需要提醒的事项'
);
const todayParts = computed(() => {
  const today = dayjs();
  const weekday = ['日', '一', '二', '三', '四', '五', '六'][today.day()];

  return {
    month: `${today.month() + 1} 月`,
    day: today.format('DD'),
    weekday: `周${weekday}`
  };
});

async function loadProjects() {
  startLoading();
  try {
    const projectRes = await fetchProjectSummary();
    projectsError.value = Boolean(projectRes.error);
    projectSummaries.value = projectRes.data ?? [];
  } finally {
    endLoading();
  }
}

function refresh() {
  void reload();
  void loadProjects();
}

function openItem(item: Api.Item.ListItem) {
  selectedItemId.value = item.id;
  drawerVisible.value = true;
}

onMounted(loadProjects);
itemChangedBus.on(refresh);
onUnmounted(() => itemChangedBus.off(refresh));
</script>

<template>
  <div class="th-workbench flex flex-col gap-14px">
    <PageHeader>
      <template #left>
        <NRadioGroup :value="scope" size="small" @update:value="changeScope">
          <NRadioButton value="mine">我负责的</NRadioButton>
          <NRadioButton value="all">全部可见</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">{{ scopeHint }}</span>
        <NSpin v-if="loading" :size="12" />
      </template>
    </PageHeader>

    <div class="workbench-stack" :aria-busy="loading">
      <PageError
        v-if="failed"
        title="今日行动加载失败"
        :message="`${scopeLabel}的提醒未能加载，请重试或切换范围。`"
        @retry="reload"
      />
      <template v-else>
        <WorkbenchBrief
          v-if="reminders"
          :active-kind="activeKind"
          :date="todayParts"
          :summary="reminders.summary"
          :scope-label="scopeLabel"
          @select-kind="changeKind"
        />
        <div v-else class="card p-20px"><NSkeleton height="76px" /></div>
      </template>

      <div class="workbench-body">
        <ActionQueue
          v-if="reminders"
          v-model:page="page"
          :active-kind="activeKind"
          :items="reminders.items"
          :summary="reminders.summary"
          :scope="scope"
          :total="total"
          :page-size="pageSize"
          @select-kind="changeKind"
          @open="openItem"
        />
        <div v-else-if="loading" class="card p-20px"><NSkeleton :repeat="4" height="72px" class="mb-12px" /></div>
        <div v-else />

        <aside class="workbench-rail">
          <NSpin :show="projectsLoading">
            <ProjectRadar :summaries="projectSummaries" :error="projectsError" @retry="loadProjects" />
          </NSpin>
          <WorkbenchLinks />
        </aside>
      </div>
    </div>
    <RecordDrawer v-model:visible="drawerVisible" :item-id="selectedItemId" />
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
