<script setup lang="ts">
defineOptions({
  name: 'WorkbenchLinks'
});

const links = [
  {
    name: 'records_board',
    title: '看板推进',
    hint: '按处理阶段拖动记录',
    icon: 'mdi:view-column-outline'
  },
  {
    name: 'records_search',
    title: '台账检索',
    hint: '用自然语言找上下文',
    icon: 'mdi:file-search-outline'
  },
  {
    name: 'summary_reports',
    title: '周报汇总',
    hint: '把本周进展变成草稿',
    icon: 'mdi:calendar-week-outline'
  }
] as const;
</script>

<template>
  <section class="workbench-links card">
    <header class="workbench-links__head">
      <span>继续工作</span>
      <small>从记录走向下一步</small>
    </header>
    <RouterLink v-for="link in links" :key="link.name" class="workbench-links__row" :to="{ name: link.name }">
      <span class="workbench-links__icon"><SvgIcon :icon="link.icon" /></span>
      <span class="workbench-links__copy">
        <strong>{{ link.title }}</strong>
        <small>{{ link.hint }}</small>
      </span>
      <SvgIcon class="workbench-links__arrow" icon="mdi:arrow-right" />
    </RouterLink>
  </section>
</template>

<style scoped>
.workbench-links {
  overflow: hidden;
}

.workbench-links__head {
  display: flex;
  align-items: baseline;
  gap: 7px;
  border-bottom: 1px solid var(--th-line);
  padding: 12px 14px;
}

.workbench-links__head span {
  color: var(--th-ink);
  font-size: 12px;
  font-weight: 680;
}

.workbench-links__head small {
  color: var(--th-muted);
  font-size: 10px;
}

.workbench-links__row {
  display: flex;
  align-items: center;
  gap: 9px;
  border-bottom: 1px solid var(--th-line);
  padding: 9px 13px;
  text-decoration: none;
  transition: background-color 0.16s ease;
}

.workbench-links__row:last-child {
  border-bottom: 0;
}

.workbench-links__row:hover {
  background: var(--th-sunken);
}

.workbench-links__icon {
  display: grid;
  width: 27px;
  height: 27px;
  flex: none;
  place-items: center;
  border-radius: 8px;
  color: rgb(var(--primary-color));
  background: var(--th-wb-accent-soft);
  font-size: 14px;
}

.workbench-links__copy {
  display: flex;
  min-width: 0;
  flex: 1;
  flex-direction: column;
}

.workbench-links__copy strong {
  color: var(--th-ink);
  font-size: 11px;
  font-weight: 620;
}

.workbench-links__copy small {
  overflow: hidden;
  color: var(--th-muted);
  font-size: 9.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workbench-links__arrow {
  flex: none;
  color: var(--th-line-strong);
  font-size: 13px;
}
</style>
