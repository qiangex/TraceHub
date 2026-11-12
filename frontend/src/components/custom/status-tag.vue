<script setup lang="ts">
import { computed } from 'vue';
import { ITEM_STATUSES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';

defineOptions({
  name: 'StatusTag'
});

const props = defineProps<{ status: Api.Item.Status }>();

const label = computed(() => labelOf(ITEM_STATUSES, props.status));
const color = computed(() => colorOf(ITEM_STATUSES, props.status));
</script>

<template>
  <NTag size="small" :bordered="false" :color="{ color: `${color}14`, textColor: color, borderColor: `${color}4d` }">
    {{ label }}
  </NTag>
</template>

<style scoped></style>
