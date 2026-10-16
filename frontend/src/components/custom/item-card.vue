<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_TYPES, PRIORITIES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';

/** 看板卡片。拖拽由页面负责，这里只负责"一张卡长什么样"。 */
defineOptions({
  name: 'ItemCard'
});

const props = defineProps<{ item: Api.Item.ListItem }>();

const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type));
const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type));
const priorityColor = computed(() => colorOf(PRIORITIES, props.item.priority));
const priorityLabel = computed(() => labelOf(PRIORITIES, props.item.priority));
const overdue = computed(() => isOverdue(props.item));
</script>

<template>
  <article
    class="group flex flex-col gap-10px rd-10px border border-l-3 border-line bg-panel p-14px transition-shadow hover:shadow-md"
    :style="{ borderLeftColor: priorityColor }"
    :title="`优先级：${priorityLabel}`"
  >
    <header class="flex items-center gap-6px">
      <span class="rd px-6px py-1px text-12px leading-20px" :style="{ color: typeColor, background: `${typeColor}14` }">
        {{ typeLabel }}
      </span>
      <span class="font-mono text-12px tabular text-muted">{{ item.code }}</span>
    </header>

    <RouterLink
      class="text-14px leading-relaxed font-500 text-ink transition-colors hover:text-primary"
      :to="{ name: 'item', params: { id: item.id } }"
    >
      {{ item.title }}
    </RouterLink>

    <footer class="flex flex-wrap items-center gap-x-12px gap-y-4px text-12px text-muted">
      <span v-if="item.project">{{ item.project.name }}</span>
      <span v-if="item.due_date" class="inline-flex items-center gap-4px" :class="overdue && 'font-500 text-danger'">
        <SvgIcon icon="mdi:calendar-month-outline" class="text-13px" />
        {{ formatDate(item.due_date) }}
      </span>
      <span v-if="item.assignee" class="inline-flex items-center gap-4px">
        <SvgIcon icon="mdi:account-outline" class="text-13px" />
        {{ item.assignee.display_name }}
      </span>
    </footer>

    <div v-if="item.tags.length" class="flex flex-wrap gap-4px">
      <span
        v-for="tag in item.tags"
        :key="tag.id"
        class="rd-4px border px-6px text-11px leading-17px"
        :style="{ color: tag.color, borderColor: `${tag.color}4d` }"
      >
        {{ tag.name }}
      </span>
    </div>
  </article>
</template>

<style scoped></style>
