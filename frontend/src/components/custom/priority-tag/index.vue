<script setup lang="ts">
import { NTag } from 'naive-ui'
import { computed } from 'vue'

import { PRIORITIES, colorOf, labelOf } from '@/constants'
import type { Priority } from '@/typings/api'

const props = defineProps<{ priority: Priority }>()

const label = computed(() => labelOf(PRIORITIES, props.priority))
const color = computed(() => colorOf(PRIORITIES, props.priority))
</script>

<template>
  <NTag size="small" :bordered="false" :color="{ color: `${color}14`, textColor: color, borderColor: `${color}4d` }">
    {{ label }}
  </NTag>
</template>
