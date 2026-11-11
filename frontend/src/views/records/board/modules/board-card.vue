<script setup lang="ts">
import { computed } from 'vue';
import type { DropdownOption } from 'naive-ui';
import { CLOSED_STATUSES, ITEM_STATUSES, ITEM_TYPES, PRIORITIES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { dueLabel, isOverdue } from '@/utils/item';
import { BOARD_STATUS_ORDER } from './board-meta';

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
}>();

const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type));
const priorityLabel = computed(() => labelOf(PRIORITIES, props.item.priority));
const priorityColor = computed(() => colorOf(PRIORITIES, props.item.priority));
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
    label: CLOSED_STATUSES.includes(status)
      ? `结束为「${labelOf(ITEM_STATUSES, status)}」`
      : `移至「${labelOf(ITEM_STATUSES, status)}」`
  }))
);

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
  >
    <header class="board-card__top">
      <span class="board-card__type">{{ typeLabel }}</span>
      <span class="board-card__code">{{ item.code }}</span>
      <span class="board-card__priority">
        <i />
        {{ priorityLabel }}
      </span>
      <NDropdown v-if="canEdit" :options="statusOptions" trigger="click" @select="handleStatusSelect">
        <NButton class="board-card__menu" size="tiny" quaternary circle title="更改状态" @mousedown.stop>
          <template #icon><SvgIcon icon="mdi:dots-horizontal" /></template>
        </NButton>
      </NDropdown>
    </header>

    <RouterLink class="board-card__title" :to="{ name: 'item', params: { id: item.id } }" draggable="false">
      {{ item.title }}
    </RouterLink>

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

<style scoped>
.board-card {
  --card-type: var(--primary-color);
  --card-priority: var(--th-muted);

  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 1px solid var(--th-line);
  border-radius: 12px;
  padding: 12px 13px;
  background:
    linear-gradient(135deg, color-mix(in srgb, var(--card-type) 3%, transparent), transparent 42%), var(--th-panel);
  box-shadow:
    0 1px 2px rgb(15 27 45 / 0.04),
    0 10px 22px -26px rgb(15 27 45 / 0.38);
  cursor: grab;
  user-select: none;
  transition:
    transform 0.18s ease,
    border-color 0.18s ease,
    box-shadow 0.18s ease,
    opacity 0.18s ease;
}

.board-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--card-type) 30%, var(--th-line));
  box-shadow: 0 14px 28px -22px rgb(15 27 45 / 0.5);
}

.board-card:active {
  cursor: grabbing;
}

.board-card.is-readonly,
.board-card.is-readonly:active {
  cursor: default;
}

.board-card.is-readonly:hover {
  transform: none;
}

.board-card.is-dragging {
  transform: scale(0.98);
  opacity: 0.42;
}

.board-card.is-overdue {
  border-color: color-mix(in srgb, var(--th-danger) 28%, var(--th-line));
}

.board-card__top {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.board-card__type {
  flex: none;
  border-radius: 999px;
  padding: 1px 7px;
  color: var(--card-type);
  background: color-mix(in srgb, var(--card-type) 10%, transparent);
  font-size: 10.5px;
  line-height: 18px;
  font-weight: 600;
}

.board-card__code {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  color: var(--th-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.board-card__priority {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  color: var(--th-muted);
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

.board-card__priority i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--card-priority);
}

.board-card__menu {
  flex: none;
  width: 24px;
  height: 24px;
  color: var(--th-muted);
}

.board-card__title {
  display: -webkit-box;
  overflow: hidden;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 640;
  line-height: 1.42;
  letter-spacing: -0.012em;
  text-decoration: none;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  transition: color 0.16s ease;
}

.board-card__title:hover {
  color: rgb(var(--primary-color));
}

.board-card__context {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.board-card__project,
.board-card__tag {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  min-width: 0;
  border-radius: 5px;
  padding: 1px 6px;
  color: var(--th-muted);
  background: var(--th-sunken);
  font-size: 11px;
  line-height: 19px;
}

.board-card__project {
  max-width: 100%;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.board-card__project svg {
  flex: none;
}

.board-card__tag {
  color: var(--tag-color);
  background: color-mix(in srgb, var(--tag-color) 9%, transparent);
}

.board-card__tag--more {
  color: var(--th-muted);
  background: var(--th-sunken);
}

.board-card__footer {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  border-top: 1px solid var(--th-line);
  padding-top: 7px;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 19px;
}

.board-card__due {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  white-space: nowrap;
}

.is-overdue .board-card__due {
  color: var(--th-danger);
  font-weight: 600;
}

.board-card__estimate {
  flex: none;
  border-radius: 4px;
  padding: 0 5px;
  background: var(--th-sunken);
  white-space: nowrap;
}

.board-card__assignee {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  margin-left: auto;
  overflow: hidden;
  white-space: nowrap;
}

.board-card__assignee > span:last-child {
  overflow: hidden;
  text-overflow: ellipsis;
}

.board-card__avatar {
  display: grid;
  flex: none;
  width: 18px;
  height: 18px;
  place-items: center;
  border-radius: 50%;
  color: rgb(var(--primary-color));
  background: color-mix(in srgb, rgb(var(--primary-color)) 11%, transparent);
  font-size: 10px;
  font-weight: 600;
}
</style>
