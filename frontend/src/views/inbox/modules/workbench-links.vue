<script setup lang="ts">
defineOptions({
  name: 'WorkbenchLinks',
});

const links = [
  {
    name: 'records_board',
    title: '看板推进',
    hint: '按处理阶段拖动记录',
    icon: 'mdi:view-column-outline',
  },
  {
    name: 'search',
    title: '台账检索',
    hint: '用自然语言找上下文',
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

<style scoped>
.workbench-links {
  overflow: hidden;
  box-shadow: var(--th-wb-card-shadow);
}

.workbench-links__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  border-bottom: 1px solid var(--th-line);
  padding: 15px 16px;
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--th-sunken) 34%, transparent),
    transparent
  );
}

.workbench-links__head > div {
  display: flex;
  align-items: baseline;
  gap: 7px;
}

.workbench-links__head span {
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 680;
  line-height: 20px;
}

.workbench-links__head small {
  color: var(--th-muted);
  font-size: 11px;
}

.workbench-links__head > svg {
  color: var(--th-line-strong);
  font-size: 14px;
}

.workbench-links__row {
  display: flex;
  align-items: center;
  gap: 10px;
  border-bottom: 1px solid var(--th-line);
  padding: 11px 14px;
  text-decoration: none;
  transition: background-color 0.16s ease;
}

.workbench-links__row:last-child {
  border-bottom: 0;
}

.workbench-links__row:hover {
  background: var(--th-sunken);
}

.workbench-links__index {
  color: var(--th-line-strong);
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 10px;
  font-variant-numeric: tabular-nums;
}

.workbench-links__icon {
  display: grid;
  width: 31px;
  height: 31px;
  flex: none;
  place-items: center;
  border-radius: 9px;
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
  font-size: 12.5px;
  font-weight: 620;
}

.workbench-links__copy small {
  overflow: hidden;
  color: var(--th-muted);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.workbench-links__arrow {
  flex: none;
  color: var(--th-line-strong);
  font-size: 13px;
}
</style>
