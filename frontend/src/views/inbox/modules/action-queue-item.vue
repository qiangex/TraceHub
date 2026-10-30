<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_TYPES, PRIORITIES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { KIND_META, reminderSignal } from './workbench-meta';

defineOptions({
  name: 'ActionQueueItem'
});

const props = defineProps<{
  entry: Api.Reminder.Item;
}>();

const emit = defineEmits<{
  open: [item: Api.Item.ListItem];
}>();

const item = computed(() => props.entry.item);
const signal = computed(() => reminderSignal(props.entry));
const kind = computed(() => KIND_META[props.entry.kind]);
const typeLabel = computed(() => labelOf(ITEM_TYPES, item.value.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, item.value.type));
const priorityLabel = computed(() => labelOf(PRIORITIES, item.value.priority));
const priorityColor = computed(() => colorOf(PRIORITIES, item.value.priority));
</script>

<template>
  <article class="queue-item" :data-kind="entry.kind">
    <span class="queue-item__rail" />

    <div class="queue-item__body">
      <div class="queue-item__topline">
        <span class="queue-item__signal">
          <SvgIcon :icon="kind.icon" />
          {{ signal }}
        </span>
        <span class="queue-item__code">{{ item.code }}</span>
        <span class="queue-item__type" :style="{ '--type-color': typeColor }">{{ typeLabel }}</span>
        <span class="queue-item__priority" :style="{ '--priority-color': priorityColor }">
          <i />
          {{ priorityLabel }}优先级
        </span>
      </div>

      <h3 class="queue-item__title">{{ item.title }}</h3>

      <div class="queue-item__meta">
        <span v-if="item.project">
          <SvgIcon icon="mdi:briefcase-outline" />
          {{ item.project.name }}
        </span>
        <span>
          <SvgIcon icon="mdi:account-outline" />
          {{ item.assignee?.display_name ?? '未指派' }}
        </span>
        <span>
          <SvgIcon icon="mdi:clock-outline" />
          {{ formatDate(item.last_activity_at) }} 更新
        </span>
      </div>
    </div>

    <div class="queue-item__side">
      <span class="queue-item__due">
        <SvgIcon icon="mdi:calendar-blank-outline" />
        {{ item.due_date ? formatDate(item.due_date) : '未设截止' }}
      </span>
      <NButton size="tiny" secondary @click="emit('open', item)">
        打开记录
        <template #icon><SvgIcon icon="mdi:arrow-right" /></template>
      </NButton>
    </div>
  </article>
</template>

<style scoped>
.queue-item {
  --queue-accent: var(--th-muted);

  position: relative;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 14px;
  overflow: hidden;
  border-bottom: 1px solid var(--th-line);
  padding: 13px 16px 13px 19px;
  transition: background-color 0.16s ease;
}

.queue-item:last-child {
  border-bottom: 0;
}

.queue-item:hover {
  background: color-mix(in srgb, var(--th-sunken) 62%, transparent);
}

.queue-item[data-kind='overdue'] {
  --queue-accent: var(--th-danger);
}

.queue-item[data-kind='due_today'] {
  --queue-accent: var(--th-warn);
}

.queue-item[data-kind='due_soon'] {
  --queue-accent: rgb(var(--primary-color));
}

.queue-item__rail {
  position: absolute;
  inset: 14px auto 14px 0;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--queue-accent);
}

.queue-item__body {
  min-width: 0;
  flex: 1;
}

.queue-item__topline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.queue-item__signal {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border-radius: 999px;
  padding: 1px 7px;
  color: var(--queue-accent);
  background: color-mix(in srgb, var(--queue-accent) 8%, transparent);
  font-size: 10px;
  line-height: 18px;
  font-weight: 650;
}

.queue-item__signal svg {
  font-size: 11px;
}

.queue-item__code {
  color: var(--th-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}

.queue-item__type {
  border-radius: 4px;
  padding: 0 5px;
  color: var(--type-color);
  background: color-mix(in srgb, var(--type-color) 8%, transparent);
  font-size: 10px;
  line-height: 18px;
}

.queue-item__priority {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--th-muted);
  font-size: 10px;
}

.queue-item__priority i {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--priority-color);
}

.queue-item__title {
  overflow: hidden;
  margin: 5px 0 4px;
  color: var(--th-ink);
  font-size: 13px;
  line-height: 21px;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.queue-item__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 13px;
  color: var(--th-muted);
  font-size: 10.5px;
}

.queue-item__meta span {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 3px;
}

.queue-item__meta svg {
  flex: none;
  font-size: 12px;
}

.queue-item__side {
  display: flex;
  flex: none;
  flex-direction: column;
  align-items: flex-end;
  gap: 6px;
}

.queue-item__due {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--th-muted);
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}

.queue-item[data-kind='overdue'] .queue-item__due,
.queue-item[data-kind='due_today'] .queue-item__due {
  color: var(--queue-accent);
  font-weight: 600;
}

@media (max-width: 760px) {
  .queue-item {
    align-items: flex-start;
    flex-wrap: wrap;
    gap: 10px;
    padding: 13px 13px 13px 17px;
  }

  .queue-item__body {
    flex-basis: calc(100% - 8px);
  }

  .queue-item__title {
    white-space: normal;
  }

  .queue-item__side {
    width: 100%;
    flex-direction: row;
    align-items: center;
    justify-content: space-between;
    padding-left: 2px;
  }
}
</style>
