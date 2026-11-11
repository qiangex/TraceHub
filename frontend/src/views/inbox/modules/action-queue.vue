<script setup lang="ts">
import { computed } from 'vue';
import { OPEN_STATUSES } from '@/constants/business';
import { LedgerView } from '@/enum';
import ActionQueueItem from './action-queue-item.vue';
import { QUEUE_FILTERS, STALE_DAYS } from './workbench-meta';
import type { QueueKind } from './workbench-meta';

defineOptions({
  name: 'ActionQueue'
});

const props = defineProps<{
  items: Api.Reminder.Item[];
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
}>();

const queueHint = computed(() => {
  if (!props.total) return `只提醒超期、到期与 ${STALE_DAYS} 天未更新事项`;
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
  name: 'records_ledger',
  query: { status: OPEN_STATUSES, view: props.scope === 'mine' ? LedgerView.Mine : LedgerView.All }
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

    <div v-if="items.length" :key="`${activeKind}-${page}`" class="action-queue__list">
      <ActionQueueItem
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
          <RouterLink class="action-queue__empty-link" :to="{ name: 'records_projects' }">看看项目</RouterLink>
        </template>
      </div>
    </div>
    <footer v-if="total > pageSize" class="action-queue__pagination">
      <NPagination v-model:page="page" :page-size="pageSize" :item-count="total" :page-slot="5" />
    </footer>
  </section>
</template>

<style scoped>
.action-queue {
  scroll-margin-top: 72px;
  overflow: hidden;
  box-shadow: var(--th-wb-card-shadow);
}

.action-queue__head {
  display: flex;
  align-items: center;
  gap: 12px;
  border-bottom: 1px solid var(--th-line);
  padding: 15px 18px;
  background: linear-gradient(180deg, color-mix(in srgb, var(--th-sunken) 34%, transparent), transparent);
}

.action-queue__heading {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: center;
  gap: 10px;
}

.action-queue__icon {
  display: grid;
  width: 34px;
  height: 34px;
  flex: none;
  place-items: center;
  border: 1px solid var(--th-wb-accent-line);
  border-radius: 9px;
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
  font-size: 17px;
}

.action-queue__heading h2 {
  margin: 0;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 680;
  line-height: 20px;
}

.action-queue__heading p {
  margin: 1px 0 0;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 16px;
}

.action-queue__ledger {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 3px;
  color: var(--th-muted);
  font-size: 12px;
  text-decoration: none;
}

.action-queue__ledger:hover {
  color: rgb(var(--primary-color));
}

.action-queue__tabs {
  display: flex;
  gap: 5px;
  overflow-x: auto;
  border-bottom: 1px solid var(--th-line);
  padding: 9px 14px;
  scrollbar-width: none;
}

.action-queue__tabs::-webkit-scrollbar {
  display: none;
}

.action-queue__tabs button {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 4px;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 6px 9px;
  color: var(--th-muted);
  background: transparent;
  font-size: 12px;
  cursor: pointer;
  transition:
    color 0.16s ease,
    background-color 0.16s ease,
    border-color 0.16s ease;
}

.action-queue__tabs button:hover {
  color: var(--th-ink);
  background: var(--th-sunken);
}

.action-queue__tabs button.is-active {
  border-color: color-mix(in srgb, rgb(var(--primary-color)) 22%, var(--th-wb-accent-line));
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
  font-weight: 620;
}

.action-queue__tabs button svg {
  font-size: 13px;
}

.action-queue__tabs button span {
  border-radius: 999px;
  padding: 0 5px;
  background: color-mix(in srgb, currentColor 8%, transparent);
  font-size: 11px;
  line-height: 17px;
  font-variant-numeric: tabular-nums;
}

.action-queue__pagination {
  display: flex;
  justify-content: flex-end;
  border-top: 1px solid var(--th-line);
  padding: 12px 16px;
}

.action-queue__list {
  max-height: min(640px, max(240px, calc(100vh - 390px)));
  overflow-y: auto;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.action-queue__empty {
  display: flex;
  min-height: 180px;
  align-items: center;
  flex-direction: column;
  justify-content: center;
  gap: 11px;
  padding: 24px;
  text-align: center;
}

.action-queue__empty-icon {
  display: grid;
  width: 48px;
  height: 48px;
  place-items: center;
  border: 1px solid var(--th-wb-accent-line);
  border-radius: 16px;
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
  font-size: 25px;
}

.action-queue__empty-copy strong {
  display: block;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
}

.action-queue__empty-copy p {
  max-width: 390px;
  margin: 4px 0 0;
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.65;
}

.action-queue__empty-actions {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 8px;
}

.action-queue__empty-link {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--th-line);
  border-radius: 6px;
  padding: 5px 11px;
  color: rgb(var(--primary-color));
  font-size: 12px;
  text-decoration: none;
  transition:
    color 0.16s ease,
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.action-queue__empty-link:hover {
  border-color: var(--th-line-strong);
  background: var(--th-sunken);
}

.action-queue__empty-link.is-primary {
  border-color: var(--th-wb-accent-line);
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
}

.action-queue__empty-link.is-primary:hover {
  filter: brightness(0.94);
}

@media (max-width: 760px) {
  .action-queue__head {
    flex-wrap: wrap;
  }

  .action-queue__ledger {
    margin-inline-start: 42px;
  }

  .action-queue__list {
    max-height: none;
  }

  .action-queue__empty {
    min-height: 220px;
    padding: 28px 18px;
  }
}
</style>
