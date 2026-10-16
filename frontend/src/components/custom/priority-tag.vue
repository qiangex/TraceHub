<script setup lang="ts">
import { computed } from 'vue';
import { PRIORITIES, colorOf, labelOf } from '@/constants/business';

defineOptions({
  name: 'PriorityTag'
});

const props = defineProps<{ priority: Api.Item.Priority }>();

const label = computed(() => labelOf(PRIORITIES, props.priority));
const color = computed(() => colorOf(PRIORITIES, props.priority));
</script>

<template>
  <NTag size="small" :bordered="false" :color="{ color: `${color}14`, textColor: color, borderColor: `${color}4d` }">
    {{ label }}
  </NTag>
</template>

<style scoped></style>
