<script setup lang="ts">
/**
 * 页面头部：标题 + 一句说明 + 右侧操作区。
 * 所有主页面共用，标题层级、间距、按钮位置只有这一份定义。
 */
defineProps<{
  title: string
  subtitle?: string
}>()
</script>

<template>
  <header class="mb-5 flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
    <div class="min-w-0">
      <h2 class="m-0 text-[19px] leading-tight font-semibold tracking-[0.2px] text-ink">{{ title }}</h2>
      <p v-if="subtitle" class="mt-1.5 mb-0 text-[13px] text-muted">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="flex shrink-0 flex-wrap items-center gap-2">
      <slot name="actions" />
    </div>
  </header>
</template>
