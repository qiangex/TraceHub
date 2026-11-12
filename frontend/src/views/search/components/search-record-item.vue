<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_TYPES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';

defineOptions({
  name: 'SearchRecordItem'
});

const props = defineProps<{ item: Api.Item.ListItem }>();
const emit = defineEmits<{ open: [item: Api.Item.ListItem] }>();

const typeLabel = computed(() => labelOf(ITEM_TYPES, props.item.type));
const typeColor = computed(() => colorOf(ITEM_TYPES, props.item.type));
const overdue = computed(() => isOverdue(props.item));
</script>

<template>
  <button type="button" class="search-record-item" @click="emit('open', item)">
    <span class="search-record-item__accent" :style="{ background: typeColor }" />

    <span class="search-record-item__content">
      <span class="search-record-item__meta">
        <span class="search-record-item__type" :style="{ color: typeColor }">{{ typeLabel }}</span>
        <span class="search-record-item__project">
          <SvgIcon icon="mdi:folder-outline" />
          {{ item.project?.name ?? '未归类' }}
        </span>
        <span class="search-record-item__code">{{ item.code }}</span>
      </span>

      <strong class="search-record-item__title">{{ item.title }}</strong>

      <span class="search-record-item__sub">
        <span>负责人 {{ item.assignee?.display_name ?? '未指派' }}</span>
        <i />
        <span :class="{ 'search-record-item__overdue': overdue }">
          {{ item.due_date ? `${formatDate(item.due_date, '')} 到期` : '未设截止日期' }}
        </span>
      </span>
    </span>

    <span class="search-record-item__tail">
      <span class="search-record-item__tags">
        <StatusTag :status="item.status" />
        <PriorityTag :priority="item.priority" />
      </span>
      <SvgIcon class="search-record-item__arrow" icon="mdi:chevron-right" />
    </span>
  </button>
</template>

<style src="@/styles/pages/search/search-record-item.css"></style>

