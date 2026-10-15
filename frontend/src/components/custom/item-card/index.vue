<script setup lang="ts">
import { CalendarDays, UserRound } from 'lucide-vue-next'
import { computed } from 'vue'

import { ITEM_TYPES, PRIORITIES, colorOf, labelOf } from '@/constants'
import type { Item } from '@/typings/api'
import { formatDate } from '@/utils/common'
import { isOverdue } from '@/utils/item'

/** 看板卡片。拖拽由页面负责，这里只负责"一张卡长什么样"。 */
const props = defineProps<{ item: Item }>()

const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type))
const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type))
const priorityColor = computed(() => colorOf(PRIORITIES, props.item.priority))
const priorityLabel = computed(() => labelOf(PRIORITIES, props.item.priority))
const overdue = computed(() => isOverdue(props.item))
</script>

<template>
  <article
    class="group flex flex-col gap-2.5 rounded-xl border border-l-[3px] border-line bg-panel p-3.5 transition-shadow hover:shadow-[0_6px_20px_rgb(15_27_45_/_8%)]"
    :style="{ borderLeftColor: priorityColor }"
    :title="`优先级：${priorityLabel}`"
  >
    <header class="flex items-center gap-1.5">
      <span class="rounded px-1.5 py-px text-xs leading-5" :style="{ color: typeColor, background: `${typeColor}14` }">
        {{ typeLabel }}
      </span>
      <span class="font-mono text-xs text-muted tabular">{{ item.code }}</span>
    </header>

    <RouterLink
      class="text-sm leading-relaxed font-medium text-ink transition-colors hover:text-accent"
      :to="`/items/${item.id}`"
    >
      {{ item.title }}
    </RouterLink>

    <footer class="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
      <span v-if="item.project">{{ item.project.name }}</span>
      <span v-if="item.due_date" class="inline-flex items-center gap-1" :class="overdue && 'font-medium text-danger'">
        <CalendarDays :size="12" />
        {{ formatDate(item.due_date) }}
      </span>
      <span v-if="item.assignee" class="inline-flex items-center gap-1">
        <UserRound :size="12" />
        {{ item.assignee.display_name }}
      </span>
    </footer>

    <div v-if="item.tags.length" class="flex flex-wrap gap-1">
      <span
        v-for="tag in item.tags"
        :key="tag.id"
        class="rounded border px-1.5 text-[11px] leading-[17px]"
        :style="{ color: tag.color, borderColor: `${tag.color}4d` }"
      >
        {{ tag.name }}
      </span>
    </div>
  </article>
</template>
