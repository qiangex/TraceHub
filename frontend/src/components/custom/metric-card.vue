<script setup lang="ts">
/**
 * 指标卡：一个大数字 + 一句口径说明。
 *
 * 待办中心、项目管理、周报汇总都在用，左侧色条表示这条数字的"性质"。
 */
defineOptions({
  name: 'MetricCard'
});

const props = withDefaults(
  defineProps<{
    label: string;
    value: number | string;
    tone?: 'primary' | 'ok' | 'danger';
  }>(),
  { tone: 'primary' }
);

const TONE_CLASS = {
  primary: 'border-l-primary',
  ok: 'border-l-ok',
  danger: 'border-l-danger'
} as const;
</script>

<template>
  <div class="card border-l-3 px-20px py-16px" :class="TONE_CLASS[props.tone]">
    <div class="text-26px leading-none font-600 tabular-nums text-ink">{{ value }}</div>
    <div class="mt-8px text-12px text-muted">{{ label }}</div>
  </div>
</template>

<style scoped></style>
