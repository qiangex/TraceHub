<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';

defineOptions({
  name: 'QaRecordItem'
});

const props = defineProps<{ item: Api.Item.ListItem }>();
const emit = defineEmits<{ open: [item: Api.Item.ListItem] }>();

const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type));
const overdue = computed(() => isOverdue(props.item));
</script>

<template>
  <button
    type="button"
    class="qa-record-item"
    @click="emit('open', item)"
  >
    <div class="qa-record-item__content">
      <div class="qa-record-item__meta">
        <span class="qa-record-item__type" :style="{ '--qa-record-type-color': typeColor }">{{ typeLabel }}</span>
        <span class="qa-record-item__project">
          <SvgIcon icon="mdi:folder-outline" />
          {{ item.project?.name ?? '未归类' }}
        </span>
      </div>

      <strong class="qa-record-item__title">{{ item.title }}</strong>

      <div class="qa-record-item__sub">
        <span>负责人 {{ item.assignee?.display_name ?? '未指派' }}</span>
        <i />
        <span :class="{ 'qa-record-item__overdue': overdue }">
          {{ item.due_date ? `${formatDate(item.due_date, '')} 到期` : '未设截止日期' }}
        </span>
      </div>
    </div>

    <div class="qa-record-item__tail">
      <div class="qa-record-item__tail-meta">
        <span class="qa-record-item__code">{{ item.code }}</span>
        <div class="qa-record-item__tags">
          <StatusTag :status="item.status" />
          <PriorityTag :priority="item.priority" />
        </div>
      </div>
      <SvgIcon icon="mdi:chevron-right" />
    </div>
  </button>
</template>

<style scoped>
.qa-record-item {
  position: relative;
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 14px;
  padding: 10px 14px;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: background-color 160ms ease;
}

.qa-record-item:hover {
  background: color-mix(in srgb, var(--qa-surface-solid) 42%, transparent);
}

.qa-record-item:focus-visible {
  outline: 2px solid var(--qa-accent);
  outline-offset: -2px;
}

.qa-record-item__content {
  min-width: 0;
  flex: 1;
}

.qa-record-item__meta,
.qa-record-item__sub {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: var(--qa-muted);
  font-size: 11px;
}

.qa-record-item__type {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 5px;
  color: var(--qa-ink-soft);
  font-weight: 600;
}

.qa-record-item__type::before {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--qa-record-type-color);
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--qa-record-type-color) 14%, transparent);
  content: '';
}

.qa-record-item__code {
  flex: 0 0 auto;
  color: var(--qa-muted);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 10px;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.015em;
  line-height: 16px;
}

.qa-record-item__project {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 4px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-record-item__project svg {
  flex: 0 0 auto;
  font-size: 12px;
  opacity: 0.68;
}

.qa-record-item__title {
  display: block;
  margin-top: 4px;
  overflow: hidden;
  color: var(--qa-ink);
  font-size: 14px;
  font-weight: 560;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-record-item__sub {
  margin-top: 5px;
}

.qa-record-item__sub i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: currentColor;
  opacity: 0.45;
}

.qa-record-item__overdue {
  color: var(--th-danger);
  font-weight: 500;
}

.qa-record-item__tail {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 9px;
  color: var(--qa-muted);
}

.qa-record-item__tail-meta {
  display: flex;
  align-items: flex-end;
  flex-direction: column;
  gap: 6px;
}

.qa-record-item__tags {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px;
}

.qa-record-item__tail > :last-child {
  font-size: 15px;
  opacity: 0.45;
  transition: transform 150ms ease;
}

.qa-record-item:hover .qa-record-item__tail > :last-child {
  transform: translateX(2px);
}

@media (max-width: 767px) {
  .qa-record-item {
    gap: 10px;
    padding: 10px 12px;
  }

  .qa-record-item__title {
    white-space: normal;
  }

  .qa-record-item__tail {
    gap: 6px;
  }

  .qa-record-item__tail > :last-child {
    display: none;
  }
}
</style>
