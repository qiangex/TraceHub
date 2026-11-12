<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_PRIORITIES, ITEM_TYPES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';
import { formatDate } from '@/utils/common';
import { KIND_META, reminderSignal } from '../modules/workbench-meta';

defineOptions({
  name: 'InboxActionQueueItem'
});

const props = defineProps<{
  entry: Api.Reminder.Entry;
}>();

const emit = defineEmits<{
  open: [item: Api.Item.ListItem];
}>();

const item = computed(() => props.entry.item);
const signal = computed(() => reminderSignal(props.entry));
const kind = computed(() => KIND_META[props.entry.kind]);
const typeLabel = computed(() => labelOf(ITEM_TYPES, item.value.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, item.value.type));
const priorityLabel = computed(() => labelOf(ITEM_PRIORITIES, item.value.priority));
const priorityColor = computed(() => colorOf(ITEM_PRIORITIES, item.value.priority));
const dueLabel = computed(() => (item.value.due_date ? formatDate(item.value.due_date) : '未设截止'));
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
        <span class="queue-item__type" :style="{ '--type-color': typeColor }">{{ typeLabel }}</span>
        <span class="queue-item__priority" :style="{ '--priority-color': priorityColor }">
          <i />
          {{ priorityLabel }}
        </span>
        <span class="queue-item__code">{{ item.code }}</span>
        <span class="queue-item__due">
          <SvgIcon icon="mdi:calendar-blank-outline" />
          {{ dueLabel }}
        </span>
      </div>

      <h3 class="queue-item__title">
        <button type="button" :title="item.title" @click="emit('open', item)">{{ item.title }}</button>
      </h3>

      <div class="queue-item__meta">
        <StatusTag :status="item.status" />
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
      <NButton size="small" secondary @click="emit('open', item)">
        查看
        <template #icon><SvgIcon icon="mdi:arrow-right" /></template>
      </NButton>
    </div>
  </article>
</template>

