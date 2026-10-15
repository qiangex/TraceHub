<script setup lang="ts">
import { computed } from 'vue'

import PriorityTag from '@/components/custom/priority-tag/index.vue'
import { ITEM_TYPES, colorOf, labelOf } from '@/constants'
import type { Item } from '@/typings/api'
import { formatDate } from '@/utils/common'
import { isOverdue } from '@/utils/item'

/**
 * 台账行：一行一条记录。
 * 列表类页面统一用行而不是卡片网格，避免每条记录都占一块独立面积。
 */
const props = defineProps<{ item: Item }>()

const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type))
const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type))
const overdue = computed(() => isOverdue(props.item))
</script>

<template>
  <RouterLink class="flex items-center gap-3 px-5 py-2.5 transition-colors hover:bg-sunken" :to="`/items/${item.id}`">
    <span class="w-[52px] shrink-0 text-xs" :style="{ color: typeColor }">{{ typeLabel }}</span>
    <span class="w-[62px] shrink-0 font-mono text-xs text-muted tabular">{{ item.code }}</span>

    <span class="min-w-0 flex-1 truncate text-[13px] text-ink">{{ item.title }}</span>

    <span class="hidden w-[104px] shrink-0 truncate text-xs text-muted lg:block">
      {{ item.project?.name ?? '未归类' }}
    </span>
    <span class="hidden w-[70px] shrink-0 truncate text-xs text-muted lg:block">
      {{ item.assignee?.display_name ?? '-' }}
    </span>
    <span
      class="w-[84px] shrink-0 text-right text-xs tabular"
      :class="overdue ? 'font-medium text-danger' : 'text-muted'"
    >
      {{ item.due_date ? formatDate(item.due_date, '') : '-' }}
    </span>
    <PriorityTag :priority="item.priority" class="shrink-0" />
  </RouterLink>
</template>
