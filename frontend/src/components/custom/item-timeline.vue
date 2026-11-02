<script setup lang="ts">
import { LOG_KINDS } from '@/constants/business';
import { formatDateTime } from '@/utils/common';

defineOptions({
  name: 'ItemTimeline'
});

defineProps<{ logs: Api.Item.Log[] }>();

/** 时间线圆点按事件类型着色，一眼能分清"人说的"和"系统干的"。 */
const KIND_COLOR: Record<string, string> = {
  comment: '#2563eb',
  status_change: '#0891b2',
  field_change: '#b45309',
  system: '#94a3b8',
  external: '#ea580c'
};

/** 字段变更的旧值/新值单独渲染，长内容换行而不是把时间线撑宽。 */
function fieldChanges(log: Api.Item.Log) {
  return log.kind === 'field_change' ? (log.meta?.changes ?? []) : [];
}
</script>

<template>
  <p v-if="!logs.length" class="m-0 text-14px text-muted">暂无跟进记录</p>

  <ol v-else class="relative m-0 list-none p-0">
    <li
      v-for="(log, index) in logs"
      :key="log.id"
      class="relative flex gap-12px"
      :class="index === logs.length - 1 ? 'pb-0' : 'pb-16px'"
    >
      <span v-if="index !== logs.length - 1" class="absolute left-4px top-14px bottom-0 w-1px bg-line" />
      <span
        class="relative z-10 mt-6px size-10px shrink-0 rd-full ring-2 ring-panel"
        :style="{ background: KIND_COLOR[log.kind] ?? '#b8bcb9' }"
      />
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-baseline gap-8px text-12px">
          <strong class="text-ink">{{ log.author?.display_name ?? '系统' }}</strong>
          <span class="text-muted">{{ LOG_KINDS[log.kind] ?? log.kind }}</span>
          <span class="tabular text-muted">{{ formatDateTime(log.occurred_at) }}</span>
        </div>
        <p class="mt-4px text-14px leading-relaxed break-words whitespace-pre-wrap">{{ log.body }}</p>
        <ul v-if="fieldChanges(log).length" class="mt-8px m-0 list-none flex flex-col gap-6px p-0">
          <li
            v-for="change in fieldChanges(log)"
            :key="change.field"
            class="flex flex-wrap items-baseline gap-x-6px gap-y-2px rd-6px bg-sunken px-8px py-5px text-12px"
          >
            <span class="shrink-0 font-500 text-ink-soft">{{ change.label }}</span>
            <span class="min-w-0 break-all text-muted line-through">{{ change.from ?? '空' }}</span>
            <span class="shrink-0 text-muted">→</span>
            <span class="min-w-0 break-all text-ink">{{ change.to ?? '空' }}</span>
            <span v-if="change.truncated" class="shrink-0 text-11px text-muted">（内容过长，仅显示开头）</span>
          </li>
        </ul>
      </div>
    </li>
  </ol>
</template>

<style scoped></style>
