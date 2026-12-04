<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_OPEN_STATUSES } from '@/constants/item';
import { LedgerView } from '@/enum';
import InboxActionQueueItem from './inbox-action-queue-item.vue';
import { QUEUE_FILTERS, STALE_DAYS } from '../modules/workbench-meta';
import type { QueueKind } from '../modules/workbench-meta';

defineOptions({
  name: 'InboxActionQueue'
});

const props = defineProps<{
  items: Api.Reminder.Entry[];
  loading: boolean;
  failed: boolean;
  summary: Api.Reminder.Summary;
  activeKind: QueueKind;
  scope: Api.Reminder.Scope;
  total: number;
  pageSize: number;
}>();

const page = defineModel<number>('page', { required: true });

const emit = defineEmits<{
  open: [item: Api.Item.ListItem];
  selectKind: [kind: QueueKind];
  retry: [];
}>();

const queueHint = computed(() => {
  if (props.loading || props.failed || !props.total) return `只提醒超期、到期与 ${STALE_DAYS} 天未更新事项`;
  const start = (page.value - 1) * props.pageSize + 1;
  return `展示 ${start}–${start + props.items.length - 1} / 共 ${props.total} 条 · 按风险排序`;
});
const emptyTitle = computed(() => (props.summary.total ? '这个分类下暂时没有提醒' : '当前没有需要提醒的事项'));
const emptyHint = computed(() =>
  props.summary.total
    ? '换个分类看看，或打开台账自行检索。'
    : `没有超期、今日到期、未来 3 天到期或 ${STALE_DAYS} 天未更新的事项，仍可查看正在推进的记录。`
);
const allRecordsLink = computed(() => ({
  name: 'ledger_items',
  query: { status: ITEM_OPEN_STATUSES, view: props.scope === 'mine' ? LedgerView.Mine : LedgerView.All }
}));
const ledgerLabel = computed(() => (props.scope === 'mine' ? '查看我的未闭环记录' : '查看全部未闭环记录'));
</script>

<template>
  <section id="workbench-queue" class="action-queue card">
    <header class="action-queue__head">
      <div class="action-queue__heading">
        <span class="action-queue__icon"><SvgIcon icon="mdi:playlist-check" /></span>
        <div>
          <h2>行动队列</h2>
          <p>{{ queueHint }}</p>
        </div>
      </div>
      <RouterLink v-if="summary.total" class="action-queue__ledger" :to="allRecordsLink">
        {{ ledgerLabel }}
        <SvgIcon icon="mdi:arrow-top-right" />
      </RouterLink>
    </header>

    <div v-if="summary.total" class="action-queue__tabs" role="group" aria-label="行动队列筛选">
      <button
        v-for="filter in QUEUE_FILTERS"
        :key="filter.key"
        type="button"
        :aria-pressed="activeKind === filter.key"
        :class="{ 'is-active': activeKind === filter.key }"
        @click="emit('selectKind', filter.key)"
      >
        {{ filter.label }}
      </button>
    </div>

    <div v-if="loading" class="p-16px" aria-busy="true" aria-label="正在加载行动队列">
      <NSkeleton :repeat="3" height="56px" class="mb-8px" />
    </div>
    <PageError v-else-if="failed" title="队列加载失败" message="请重试或切换分类。" @retry="emit('retry')" />
    <div v-else-if="items.length" :key="`${activeKind}-${page}`" class="action-queue__list">
      <InboxActionQueueItem
        v-for="entry in items"
        :key="`${entry.kind}-${entry.item.id}`"
        :entry="entry"
        @open="item => emit('open', item)"
      />
    </div>

    <div v-else class="action-queue__empty">
      <span class="action-queue__empty-icon">
        <SvgIcon :icon="summary.total ? 'mdi:filter-remove-outline' : 'mdi:check-decagram-outline'" />
      </span>
      <div class="action-queue__empty-copy">
        <strong>{{ emptyTitle }}</strong>
        <p>{{ emptyHint }}</p>
      </div>
      <div class="action-queue__empty-actions">
        <NButton v-if="summary.total && activeKind !== 'all'" size="small" secondary @click="emit('selectKind', 'all')">
          查看全部
        </NButton>
        <template v-else-if="!summary.total">
          <RouterLink class="action-queue__empty-link is-primary" :to="allRecordsLink">
            {{ ledgerLabel }}
          </RouterLink>
          <RouterLink class="action-queue__empty-link" :to="{ name: 'ledger_projects' }">看看项目</RouterLink>
        </template>
      </div>
    </div>
    <footer v-if="!loading && !failed && total > pageSize" class="action-queue__pagination">
      <NPagination v-model:page="page" :page-size="pageSize" :item-count="total" :page-slot="5" />
    </footer>
  </section>
</template>

