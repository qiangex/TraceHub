<script setup lang="ts">
defineProps<{ collapsed?: boolean }>()
</script>

<template>
  <div class="flex items-center gap-2.5 overflow-hidden px-[18px] py-[18px]">
    <span
      class="grid size-[34px] shrink-0 place-items-center rounded-[10px] bg-accent text-xs font-bold tracking-wide text-white"
    >
      TH
    </span>
    <div v-if="!collapsed" class="min-w-0">
      <div class="truncate text-sm font-semibold text-ink">TraceHub</div>
      <div class="truncate text-[11px] text-muted">需求与整改台账</div>
    </div>
  </div>
</template>
