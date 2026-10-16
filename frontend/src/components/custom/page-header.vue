<script setup lang="ts">
/**
 * 页面头部：标题 + 一句说明 + 右侧操作区。
 *
 * 所有主页面共用，标题层级、间距、按钮位置只有这一份定义，
 * 页面自己不要再写一遍大标题。
 */
defineOptions({
  name: 'PageHeader'
});

defineProps<{
  title: string;
  subtitle?: string;
}>();
</script>

<template>
  <header class="mb-16px flex flex-col gap-12px sm:flex-row sm:items-start sm:justify-between sm:gap-16px">
    <div class="min-w-0">
      <h2 class="m-0 text-19px leading-tight font-600 text-ink">{{ title }}</h2>
      <p v-if="subtitle" class="mt-6px mb-0 text-13px text-muted">{{ subtitle }}</p>
    </div>
    <div v-if="$slots.actions" class="flex shrink-0 flex-wrap items-center gap-8px">
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped></style>
