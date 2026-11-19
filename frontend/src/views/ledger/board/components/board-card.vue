<script setup lang="ts">
import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { ITEM_CLOSED_STATUSES, ITEM_PRIORITIES, ITEM_STATUSES, ITEM_TYPES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';
import { formatDate } from '@/utils/common';
import { dueLabel, isOverdue } from '@/utils/item';
import { BOARD_STATUS_ORDER } from '../modules/board-meta';

defineOptions({
  name: 'BoardCard'
});

const props = defineProps<{
  item: Api.Item.ListItem;
  dragging: boolean;
  canEdit: boolean;
}>();

const emit = defineEmits<{
  changeStatus: [status: Api.Item.Status];
  open: [];
}>();

const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type));
const priorityLabel = computed(() => labelOf(ITEM_PRIORITIES, props.item.priority));
const priorityColor = computed(() => colorOf(ITEM_PRIORITIES, props.item.priority));
const overdue = computed(() => isOverdue(props.item));
const dueText = computed(() => dueLabel(props.item) ?? formatDate(props.item.due_date, ''));
const initials = computed(() => {
  const name = props.item.assignee?.display_name.trim();

  if (!name) return '—';

  return /[\u4e00-\u9fff]/.test(name) ? name.slice(0, 1) : name.slice(0, 2).toUpperCase();
});
const visibleTags = computed(() => props.item.tags.slice(0, 3));
const extraTagCount = computed(() => Math.max(0, props.item.tags.length - visibleTags.value.length));
const statusOptions = computed<DropdownOption[]>(() =>
  BOARD_STATUS_ORDER.filter(status => status !== props.item.status).map(status => ({
    key: status,
    label: ITEM_CLOSED_STATUSES.includes(status)
      ? `结束为「${labelOf(ITEM_STATUSES, status)}」`
      : `移至「${labelOf(ITEM_STATUSES, status)}」`
  }))
);

let pointerOrigin: { x: number; y: number } | null = null;

function onPointerDown(event: PointerEvent) {
  pointerOrigin = { x: event.clientX, y: event.clientY };
}

function onCardClick(event: MouseEvent) {
  const origin = pointerOrigin;
  pointerOrigin = null;

  if (origin && Math.hypot(event.clientX - origin.x, event.clientY - origin.y) > 4) return;

  emit('open');
}

function handleStatusSelect(key: string | number) {
  emit('changeStatus', key as Api.Item.Status);
}
</script>

<template>
  <article
    class="board-card"
    :class="{ 'is-dragging': dragging, 'is-overdue': overdue, 'is-readonly': !canEdit }"
    :style="{ '--card-type': typeColor, '--card-priority': priorityColor }"
    :title="`最后更新 ${formatDate(item.last_activity_at)}`"
    @pointerdown="onPointerDown"
    @click="onCardClick"
  >
    <header class="board-card__top">
      <span class="board-card__type">{{ typeLabel }}</span>
      <span class="board-card__code">{{ item.code }}</span>
      <span class="board-card__priority">
        <i />
        {{ priorityLabel }}
      </span>
      <NDropdown v-if="canEdit" :options="statusOptions" trigger="click" @select="handleStatusSelect">
        <NButton
          class="board-card__menu"
          size="tiny"
          quaternary
          circle
          title="更改状态"
          @mousedown.stop
          @click.stop
        >
          <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
        </NButton>
      </NDropdown>
    </header>

    <button class="board-card__title" type="button" draggable="false" @click.stop="onCardClick">
      {{ item.title }}
    </button>

    <div v-if="item.project || item.tags.length" class="board-card__context">
      <span v-if="item.project" class="board-card__project">
        <SvgIcon icon="mdi:folder-outline" />
        {{ item.project.name }}
      </span>
      <span v-for="tag in visibleTags" :key="tag.id" class="board-card__tag" :style="{ '--tag-color': tag.color }">
        {{ tag.name }}
      </span>
      <span v-if="extraTagCount" class="board-card__tag board-card__tag--more">+{{ extraTagCount }}</span>
    </div>

    <footer class="board-card__footer">
      <span v-if="item.due_date" class="board-card__due">
        <SvgIcon icon="mdi:calendar-blank-outline" />
        {{ dueText }}
      </span>
      <span v-if="item.estimated_days" class="board-card__estimate">{{ item.estimated_days }} 人天</span>

      <span class="board-card__assignee">
        <span class="board-card__avatar" aria-hidden="true">{{ initials }}</span>
        <span>{{ item.assignee?.display_name ?? '未指派' }}</span>
      </span>
    </footer>
  </article>
</template>

