<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';

/**
 * 台账行：一行一条记录。
 *
 * 列表类页面统一用行而不是卡片网格，避免每条记录都占一块独立面积。
 */
defineOptions({
  name: 'ItemRow'
});

const props = defineProps<{ item: Api.Item.ListItem }>();

const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type));
const overdue = computed(() => isOverdue(props.item));
</script>

<template>
  <RouterLink
    class="flex items-center gap-12px px-16px py-10px transition-colors hover:bg-sunken"
    :to="{ name: 'item', params: { id: item.id } }"
  >
    <span class="w-52px shrink-0 text-12px" :style="{ color: typeColor }">{{ typeLabel }}</span>
    <span class="w-62px shrink-0 font-mono text-12px tabular text-muted">{{ item.code }}</span>

    <span class="min-w-0 flex-1 truncate text-13px text-ink">{{ item.title }}</span>

    <span class="hidden w-104px shrink-0 truncate text-12px text-muted lg:block">
      {{ item.project?.name ?? '未归类' }}
    </span>
    <span class="hidden w-70px shrink-0 truncate text-12px text-muted lg:block">
      {{ item.assignee?.display_name ?? '-' }}
    </span>
    <span class="w-84px shrink-0 text-right text-12px tabular" :class="overdue ? 'font-500 text-danger' : 'text-muted'">
      {{ item.due_date ? formatDate(item.due_date, '') : '-' }}
    </span>
    <PriorityTag :priority="item.priority" class="shrink-0" />
  </RouterLink>
</template>

<style scoped></style>
