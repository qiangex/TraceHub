<script setup lang="ts">
import { LOG_KINDS } from '@/constants'
import type { UpdateLog } from '@/typings/api'
import { formatDateTime } from '@/utils/common'

defineProps<{ logs: UpdateLog[] }>()

/** 时间线圆点按事件类型着色，一眼能分清"人说的"和"系统干的"。 */
const KIND_COLOR: Record<string, string> = {
  comment: '#2563eb',
  status_change: '#0891b2',
  field_change: '#b45309',
  system: '#94a3b8',
  external: '#ea580c',
}
</script>

<template>
  <p v-if="!logs.length" class="text-sm text-muted">暂无跟进记录</p>

  <ol v-else class="relative m-0 list-none p-0">
    <li
      v-for="(log, index) in logs"
      :key="log.id"
      class="relative flex gap-3"
      :class="index === logs.length - 1 ? 'pb-0' : 'pb-4'"
    >
      <span v-if="index !== logs.length - 1" class="absolute top-3.5 bottom-0 left-[4px] w-px bg-line" />
      <span
        class="relative z-10 mt-1.5 size-2.5 shrink-0 rounded-full ring-2 ring-panel"
        :style="{ background: KIND_COLOR[log.kind] ?? '#b8bcb9' }"
      />
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-baseline gap-2 text-xs">
          <strong class="text-ink">{{ log.author?.display_name ?? '系统' }}</strong>
          <span class="text-muted">{{ LOG_KINDS[log.kind] ?? log.kind }}</span>
          <span class="text-muted tabular">{{ formatDateTime(log.occurred_at) }}</span>
        </div>
        <p class="mt-1 text-sm leading-relaxed break-words whitespace-pre-wrap">{{ log.body }}</p>
      </div>
    </li>
  </ol>
</template>
