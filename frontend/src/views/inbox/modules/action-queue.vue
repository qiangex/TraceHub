<script setup lang="ts">
import { computed } from 'vue';
import ActionQueueItem from './action-queue-item.vue';
import { QUEUE_FILTERS } from './workbench-meta';
import type { QueueFilter, QueueKind } from './workbench-meta';

defineOptions({
  name: 'ActionQueue'
});

const props = defineProps<{
  items: Api.Reminder.Item[];
  summary: Api.Reminder.Summary;
  loading: boolean;
}>();

const activeKind = defineModel<QueueKind>('activeKind', { required: true });

const emit = defineEmits<{
  open: [item: Api.Item.ListItem];
}>();

const filteredItems = computed(() =>
  activeKind.value === 'all' ? props.items : props.items.filter(entry => entry.kind === activeKind.value)
);
const allRecordsLink = computed(() => ({
  name: 'records_ledger',
  query: { status: ['pending', 'in_progress', 'on_hold'] }
}));

function countOf(filter: QueueFilter): number {
  if (filter.key === 'all') return props.summary.total;

  return props.summary[filter.key];
}
</script>

<template>
  <section id="workbench-queue" class="action-queue card">
    <header class="action-queue__head">
      <div class="action-queue__heading">
        <span class="action-queue__icon"><SvgIcon icon="mdi:source-branch" /></span>
        <h2>行动队列</h2>
      </div>
      <RouterLink class="action-queue__ledger" :to="allRecordsLink">
        打开台账
        <SvgIcon icon="mdi:arrow-top-right" />
      </RouterLink>
    </header>

    <div v-if="summary.total" class="action-queue__tabs" role="tablist" aria-label="行动队列筛选">
      <button
        v-for="filter in QUEUE_FILTERS"
        :key="filter.key"
        type="button"
        role="tab"
        :aria-selected="activeKind === filter.key"
        :class="{ 'is-active': activeKind === filter.key }"
        @click="activeKind = filter.key"
      >
        <SvgIcon :icon="filter.icon" />
        {{ filter.label }}
        <span>{{ countOf(filter) }}</span>
      </button>
    </div>

    <NSpin :show="loading" class="action-queue__spin">
      <div v-if="filteredItems.length" class="action-queue__list">
        <ActionQueueItem
          v-for="entry in filteredItems"
          :key="`${entry.kind}-${entry.item.id}`"
          :entry="entry"
          @open="item => emit('open', item)"
        />
      </div>

      <div v-else class="action-queue__empty">
        <SvgIcon :icon="summary.total ? 'mdi:filter-remove-outline' : 'mdi:check-circle-outline'" />
        <span>{{ summary.total ? '当前筛选下没有记录' : '当前没有需要优先处理的记录' }}</span>
        <NButton v-if="summary.total && activeKind !== 'all'" size="tiny" secondary @click="activeKind = 'all'">
          查看全部关注
        </NButton>
        <RouterLink v-else-if="!summary.total" class="action-queue__empty-link" :to="allRecordsLink">
          去台账查看
        </RouterLink>
      </div>
    </NSpin>
  </section>
</template>

<style scoped>
.action-queue {
  scroll-margin-top: 72px;
  overflow: hidden;
}

.action-queue__head {
  display: flex;
  align-items: center;
  gap: 12px;
  border-bottom: 1px solid var(--th-line);
  padding: 15px 16px;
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
  width: 32px;
  height: 32px;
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
  font-size: 14px;
  font-weight: 680;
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
  gap: 4px;
  overflow-x: auto;
  border-bottom: 1px solid var(--th-line);
  padding: 9px 12px;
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
  border-radius: 7px;
  padding: 5px 8px;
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
  border-color: var(--th-wb-accent-line);
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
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

.action-queue__spin {
  display: block;
}

.action-queue__list {
  max-height: min(520px, calc(100vh - 430px));
  overflow-y: auto;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.action-queue__empty {
  display: flex;
  min-height: 118px;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 20px 16px;
  color: var(--th-muted);
  font-size: 12px;
}

.action-queue__empty > svg {
  flex: none;
  font-size: 18px;
}

.action-queue__empty .n-button,
.action-queue__empty-link {
  margin-inline-start: auto;
}

.action-queue__empty-link {
  color: rgb(var(--primary-color));
  font-size: 12px;
  text-decoration: none;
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

  .action-queue__empty .n-button,
  .action-queue__empty-link {
    margin-inline-start: 0;
  }
}
</style>
