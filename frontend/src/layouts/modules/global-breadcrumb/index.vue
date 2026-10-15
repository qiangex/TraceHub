<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'

/**
 * 面包屑直接读路由 matched，页面不用自己传。
 *
 * 只在"分组 + 页面"两级时才显示：单层页面的标题就写在页面里，
 * 再在顶栏重复一遍同一个词，一屏里会出现两个一样的标题。
 */
const route = useRoute()

const crumbs = computed(() => {
  const matched = route.matched
    .filter((record) => record.meta?.title)
    .map((record) => ({ title: record.meta.title as string, path: record.path }))

  return matched.length > 1 ? matched : []
})
</script>

<template>
  <nav class="flex min-w-0 items-center gap-1.5 text-[13px] text-muted">
    <template v-for="(crumb, index) in crumbs" :key="crumb.path">
      <span v-if="index > 0" class="shrink-0 text-line-strong">/</span>
      <span :class="index === crumbs.length - 1 ? 'truncate text-ink' : 'shrink-0'">{{ crumb.title }}</span>
    </template>
  </nav>
</template>
