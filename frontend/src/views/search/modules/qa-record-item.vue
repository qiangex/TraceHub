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
  <button type="button" class="qa-record-item" @click="emit('open', item)">
    <span class="qa-record-item__accent" :style="{ background: typeColor }" />

    <span class="qa-record-item__content">
      <span class="qa-record-item__meta">
        <span class="qa-record-item__type" :style="{ color: typeColor }">{{ typeLabel }}</span>
        <span class="qa-record-item__project">
          <SvgIcon icon="mdi:folder-outline" />
          {{ item.project?.name ?? '未归类' }}
        </span>
        <span class="qa-record-item__code">{{ item.code }}</span>
      </span>

      <strong class="qa-record-item__title">{{ item.title }}</strong>

      <span class="qa-record-item__sub">
        <span>负责人 {{ item.assignee?.display_name ?? '未指派' }}</span>
        <i />
        <span :class="{ 'qa-record-item__overdue': overdue }">
          {{ item.due_date ? `${formatDate(item.due_date, '')} 到期` : '未设截止日期' }}
        </span>
      </span>
    </span>

    <span class="qa-record-item__tail">
      <span class="qa-record-item__tags">
        <StatusTag :status="item.status" />
        <PriorityTag :priority="item.priority" />
      </span>
      <SvgIcon class="qa-record-item__arrow" icon="mdi:chevron-right" />
    </span>
  </button>
</template>

<style scoped>
.qa-record-item {
  display: grid;
  width: 100%;
  min-width: 0;
  align-items: center;
  gap: 12px;
  grid-template-columns: 3px minmax(0, 1fr) auto;
  padding: 11px 16px 11px 14px;
  border: 0;
  border-radius: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition:
    background-color 160ms ease,
    box-shadow 160ms ease;
}

.qa-record-item:hover {
  background: color-mix(in srgb, var(--qa-accent-soft) 58%, transparent);
  box-shadow: inset 3px 0 var(--qa-accent);
}

.qa-record-item:focus-visible {
  outline: 2px solid var(--qa-accent);
  outline-offset: -2px;
}

.qa-record-item__accent {
  width: 3px;
  height: 100%;
  min-height: 42px;
  border-radius: 999px;
  opacity: 0.8;
}

.qa-record-item__content {
  min-width: 0;
}

.qa-record-item__meta,
.qa-record-item__sub {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  color: var(--th-muted);
  font-size: var(--qa-font-meta);
}

.qa-record-item__type {
  flex: 0 0 auto;
  font-size: var(--qa-font-label);
  font-weight: 600;
}

.qa-record-item__project {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 3px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-record-item__project svg {
  flex: 0 0 auto;
  font-size: 11px;
  opacity: 0.65;
}

.qa-record-item__code {
  margin-left: auto;
  flex: 0 0 auto;
  font-variant-numeric: tabular-nums;
}

.qa-record-item__title {
  display: block;
  margin-top: 5px;
  overflow: hidden;
  color: var(--th-ink);
  font-size: var(--qa-font-item);
  font-weight: 620;
  line-height: 1.5;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.qa-record-item__sub {
  gap: 6px;
  margin-top: 4px;
  font-size: var(--qa-font-label);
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
  font-weight: 600;
}

.qa-record-item__tail {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 10px;
}

.qa-record-item__tags {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 4px;
}

.qa-record-item__arrow {
  color: var(--th-muted);
  font-size: 14px;
  transition:
    color 150ms ease,
    transform 150ms ease;
}

.qa-record-item:hover .qa-record-item__arrow {
  color: var(--qa-accent);
  transform: translateX(2px);
}

@media (max-width: 640px) {
  .qa-record-item {
    align-items: start;
    padding: 11px 13px 11px 11px;
    grid-template-columns: 3px minmax(0, 1fr);
  }

  .qa-record-item__title {
    white-space: normal;
  }

  .qa-record-item__code {
    display: none;
  }

  .qa-record-item__tail {
    grid-column: 2;
    justify-content: space-between;
  }

  .qa-record-item__tags {
    justify-content: flex-start;
  }
}
</style>
