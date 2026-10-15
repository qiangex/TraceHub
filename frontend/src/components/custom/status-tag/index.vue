<script setup lang="ts">
import { NTag } from 'naive-ui'
import { computed } from 'vue'

import { ITEM_STATUSES, colorOf, labelOf } from '@/constants'
import type { ItemStatus } from '@/typings/api'

const props = defineProps<{ status: ItemStatus }>()

const label = computed(() => labelOf(ITEM_STATUSES, props.status))
const color = computed(() => colorOf(ITEM_STATUSES, props.status))
</script>

<template>
  <NTag size="small" :bordered="false" :color="{ color: `${color}14`, textColor: color, borderColor: `${color}4d` }">
    {{ label }}
  </NTag>
</template>
