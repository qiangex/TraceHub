<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import dayjs from 'dayjs';
import { useLoading } from '@sa/hooks';
import { itemChangedBus } from '@/utils/event-bus';
import { fetchProjectSummaries } from '@/service/api';
import { useActionQueue } from '@/hooks/business/use-action-queue';
import { readQueryEnum, useQueryWriter } from '@/hooks/common/route-query';
import InboxActionQueue from './components/inbox-action-queue.vue';
import InboxProjectRadar from './components/inbox-project-radar.vue';
import InboxWorkbenchBrief from './components/inbox-workbench-brief.vue';
import InboxWorkbenchLinks from './components/inbox-workbench-links.vue';
import { QUEUE_FILTERS } from './modules/workbench-meta';
import type { QueueKind } from './modules/workbench-meta';

/**
 * 今日行动：把散在项目里的需求、整改和待跟进，收束成今天能推进的动作。
 *
 * 技术路由仍叫 inbox，菜单权限和外部链接保持稳定；页面只负责"分诊与出发"，
 * 具体修改仍在台账、看板或详情页完成。
 */
const route = useRoute();
const writeQuery = useQueryWriter();
const scopeOptions = ['mine', 'all'] as const;
const kindOptions = QUEUE_FILTERS.map(item => item.key);
const initialScope = readQueryEnum(route.query.scope, scopeOptions, 'mine');
const initialKind = readQueryEnum(route.query.kind, kindOptions, 'all');
const { scope, activeKind, page, pageSize, reminders, total, failed, loading, reload, changeScope, changeKind } =
  useActionQueue(initialScope, initialKind);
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
    const projectRes = await fetchProjectSummaries();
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

function changeScopeAndQuery(value: Api.Reminder.Scope) {
  changeScope(value);
  writeQuery({ scope: value === 'mine' ? undefined : value, kind: undefined });
}

function changeKindAndQuery(value: QueueKind) {
  changeKind(value);
  writeQuery({ kind: value === 'all' ? undefined : value });
}

watch(
  () => [route.query.scope, route.query.kind] as const,
  () => {
    const nextScope = readQueryEnum(route.query.scope, scopeOptions, 'mine');
    const nextKind = readQueryEnum(route.query.kind, kindOptions, 'all');
    if (nextScope !== scope.value) changeScope(nextScope);
    if (nextKind !== activeKind.value) changeKind(nextKind);
  }
);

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
        <NRadioGroup :value="scope" size="small" @update:value="changeScopeAndQuery">
          <NRadioButton value="mine">我负责的</NRadioButton>
          <NRadioButton value="all">全部可见</NRadioButton>
        </NRadioGroup>
        <span class="text-12px text-muted">{{ scopeHint }}</span>
        <NSpin v-if="loading && !reminders" :size="12" />
      </template>
    </PageHeader>

    <div class="workbench-stack">
      <PageError
        v-if="failed && !reminders"
        title="今日行动加载失败"
        :message="`${scopeLabel}的提醒未能加载，请重试或切换范围。`"
        @retry="reload"
      />
      <template v-else>
        <InboxWorkbenchBrief v-if="reminders" :date="todayParts" :summary="reminders.summary" :scope-label="scopeLabel" />
        <div v-else class="card p-20px"><NSkeleton height="76px" /></div>
      </template>

      <div class="workbench-body">
        <InboxActionQueue
          v-if="reminders"
          v-model:page="page"
          :active-kind="activeKind"
          :items="reminders.items"
          :loading="loading"
          :failed="failed"
          :summary="reminders.summary"
          :scope="scope"
          :total="total"
          :page-size="pageSize"
          @select-kind="changeKindAndQuery"
          @open="openItem"
          @retry="reload"
        />
        <div v-else-if="loading" class="card p-20px"><NSkeleton :repeat="4" height="72px" class="mb-12px" /></div>
        <div v-else />

        <aside class="workbench-rail">
          <NSpin :show="projectsLoading">
            <InboxProjectRadar :summaries="projectSummaries" :error="projectsError" @retry="loadProjects" />
          </NSpin>
          <InboxWorkbenchLinks />
        </aside>
      </div>
    </div>
    <ItemDrawer v-model:visible="drawerVisible" :item-id="selectedItemId" />
  </div>
</template>

<style src="@/styles/pages/inbox/workbench.css"></style>
