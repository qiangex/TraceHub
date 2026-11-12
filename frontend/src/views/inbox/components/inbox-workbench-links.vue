<script setup lang="ts">
defineOptions({
  name: 'InboxWorkbenchLinks',
});

const links = [
  {
    name: 'ledger_board',
    title: '看板推进',
    hint: '按处理阶段拖动记录',
    icon: 'mdi:view-column-outline',
  },
  {
    name: 'search',
    title: '智能检索',
    hint: '用自然语言找记录和资料',
    icon: 'mdi:file-search-outline',
  },
  {
    name: 'summary_reports',
    title: '周报汇总',
    hint: '把本周进展变成草稿',
    icon: 'mdi:calendar-week-outline',
  },
] as const;
</script>

<template>
  <section class="workbench-links card">
    <header class="workbench-links__head">
      <div>
        <span>继续工作</span>
        <small>从记录走向下一步</small>
      </div>
      <SvgIcon icon="mdi:arrow-top-right" />
    </header>
    <RouterLink
      v-for="(link, index) in links"
      :key="link.name"
      class="workbench-links__row"
      :to="{ name: link.name }"
    >
      <span class="workbench-links__index">{{ String(index + 1).padStart(2, '0') }}</span>
      <span class="workbench-links__icon"><SvgIcon :icon="link.icon" /></span>
      <span class="workbench-links__copy">
        <strong>{{ link.title }}</strong>
        <small>{{ link.hint }}</small>
      </span>
      <SvgIcon class="workbench-links__arrow" icon="mdi:arrow-right" />
    </RouterLink>
  </section>
</template>

