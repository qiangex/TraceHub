<script setup lang="ts">
/**
 * 页面工具条：一行放「上下文摘要 + 操作区」。
 *
 * 主页面统一用它，间距与按钮位置只有这一份定义。
 *
 * 标题是**可选**的：顶部标签页 + 面包屑已经说明了当前在哪一页，
 * 页面里再复述一遍标题只是白占一行。所以默认不写 title，
 * 把「当前视图 / 条数 / 时间范围」这类真正有用的上下文放 `left` 插槽，
 * 只有确实需要一句解释的页面才传 title / subtitle。
 */
defineOptions({
  name: 'PageHeader'
});

withDefaults(
  defineProps<{
    title?: string;
    subtitle?: string;
  }>(),
  {
    title: '',
    subtitle: ''
  }
);

const slots = defineSlots<{
  default?: () => any;
  left?: () => any;
  actions?: () => any;
}>();
</script>

<template>
  <header
    v-if="title || subtitle || slots.left || slots.actions"
    class="mb-14px flex flex-wrap items-center gap-x-10px gap-y-8px"
  >
    <h2 v-if="title" class="m-0 text-15px leading-22px font-600 text-ink">{{ title }}</h2>
    <span v-if="subtitle" class="text-12px text-muted">{{ subtitle }}</span>
    <slot name="left" />
    <div v-if="slots.actions" class="ml-auto flex shrink-0 flex-wrap items-center gap-8px">
      <slot name="actions" />
    </div>
  </header>
</template>

<style scoped></style>
