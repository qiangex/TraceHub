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
        <span class="qa-record-item__type" :style="{ color: typeColor }">{{ typeLabel }}</span>
        <span class="qa-record-item__code">{{ item.code }}</span>
        <span class="qa-record-item__project">{{ item.project?.name ?? '未归类' }}</span>
      </div>

      <strong class="qa-record-item__title">{{ item.title }}</strong>

      <div class="qa-record-item__sub">
        <span>{{ item.assignee?.display_name ?? '未指派' }}</span>
        <i />
        <span :class="{ 'qa-record-item__overdue': overdue }">
          {{ item.due_date ? `${formatDate(item.due_date, '')} 到期` : '未设截止日期' }}
        </span>
      </div>
    </div>

    <div class="qa-record-item__tail">
      <PriorityTag :priority="item.priority" />
      <SvgIcon icon="mdi:chevron-right" />
    </div>
  </button>
</template>

<style scoped>
.qa-record-item {
  display: flex;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 14px;
  padding: 12px 17px;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: background-color 150ms ease;
}

.qa-record-item:hover {
  background: var(--qa-hover);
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
  gap: 7px;
  color: var(--qa-muted);
  font-size: 12px;
}

.qa-record-item__type {
  flex: 0 0 auto;
  font-weight: 600;
}

.qa-record-item__code {
  flex: 0 0 auto;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-variant-numeric: tabular-nums;
}

.qa-record-item__project {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-record-item__title {
  display: block;
  margin-top: 3px;
  overflow: hidden;
  color: var(--qa-ink);
  font-size: 14px;
  font-weight: 550;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-record-item__sub {
  margin-top: 4px;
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
  gap: 8px;
  color: var(--qa-muted);
}

.qa-record-item__tail > :last-child {
  font-size: 15px;
  opacity: 0.45;
}

@media (max-width: 767px) {
  .qa-record-item {
    gap: 9px;
    padding: 11px 14px;
  }

  .qa-record-item__title {
    white-space: normal;
  }

  .qa-record-item__tail {
    gap: 4px;
  }

  .qa-record-item__tail > :last-child {
    display: none;
  }
}
</style>
