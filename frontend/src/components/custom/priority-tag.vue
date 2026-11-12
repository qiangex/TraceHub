<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_PRIORITIES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';

defineOptions({
  name: 'PriorityTag'
});

const props = defineProps<{ priority: Api.Item.Priority }>();

const label = computed(() => labelOf(ITEM_PRIORITIES, props.priority));
const color = computed(() => colorOf(ITEM_PRIORITIES, props.priority));
</script>

<template>
  <NTag size="small" :bordered="false" :color="{ color: `${color}14`, textColor: color, borderColor: `${color}4d` }">
    {{ label }}
  </NTag>
</template>

<style scoped></style>
