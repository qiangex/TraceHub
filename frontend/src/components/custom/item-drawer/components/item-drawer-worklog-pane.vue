<script setup lang="ts">
import { formatDateTimeSeconds, formatWorklogTime } from '@/utils/common';

defineOptions({
  name: 'ItemDrawerWorklogPane'
});

defineProps<{
  item: Api.Item.Detail;
  worklogs: Api.Worklog.ListItem[];
}>();

function formatDays(value?: number | null) {
  return value === null || value === undefined ? '-' : `${value} 人天`;
}
</script>

<template>
  <section
    id="item-drawer-pane-worklog"
    class="item-drawer__pane"
    role="tabpanel"
    aria-labelledby="item-drawer-tab-worklog"
  >
    <dl class="item-drawer__stats">
      <div>
        <dt>估点</dt>
        <dd class="tabular-nums">{{ formatDays(item.estimated_days) }}</dd>
      </div>
      <div>
        <dt>已报工时</dt>
        <dd class="tabular-nums item-drawer__accent">{{ formatDays(item.actual_days) }}</dd>
      </div>
      <div>
        <dt>工时笔数</dt>
        <dd class="tabular-nums">{{ item.worklog_count }} 笔</dd>
      </div>
    </dl>

    <section class="item-drawer__section">
      <div class="item-drawer__section-head">
        <h3>工时明细</h3>
        <span>{{ worklogs.length }} / {{ item.worklog_count }} 笔</span>
      </div>
      <ul v-if="worklogs.length" class="item-drawer__worklogs">
        <li v-for="worklog in worklogs" :key="worklog.id">
          <div class="item-drawer__worklog-head">
            <span class="tabular-nums" :title="`录入 ${formatDateTimeSeconds(worklog.created_at)}`">
              {{ formatWorklogTime(worklog.work_date, worklog.created_at) }}
            </span>
            <span class="item-drawer__worklog-user">
              <SvgIcon icon="mdi:account-outline" />
              {{ worklog.user?.display_name ?? '未知成员' }}
            </span>
            <strong class="tabular-nums">{{ worklog.days }} 人天</strong>
          </div>
          <p v-if="worklog.note || worklog.content" class="item-drawer__worklog-note">
            {{ worklog.note || worklog.content }}
          </p>
        </li>
      </ul>
      <div v-else class="item-drawer__empty-state item-drawer__empty-state--compact">
        <SvgIcon icon="mdi:clock-outline" />
        <span>暂无工时记录</span>
      </div>
    </section>
  </section>
</template>

<style scoped>
.item-drawer__stats {
  display: grid;
  gap: 10px;
  margin: 0 0 18px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 10px 14px;
  background: var(--th-sunken);
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.item-drawer__stats > div {
  min-width: 0;
  padding-left: 12px;
  border-left: 1px solid var(--th-line);
}

.item-drawer__stats > div:first-child {
  border-left: 0;
  padding-left: 0;
}

.item-drawer__stats dt {
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.45;
}

.item-drawer__stats dd {
  margin: 2px 0 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.item-drawer__accent {
  color: var(--item-accent) !important;
}

.item-drawer__worklogs {
  margin: 0;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 0;
  list-style: none;
}

.item-drawer__worklogs li {
  min-width: 0;
  padding: 10px 12px;
}

.item-drawer__worklogs li + li {
  border-top: 1px solid var(--th-line);
}

.item-drawer__worklog-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 9px;
  color: var(--th-muted);
  font-size: 10.5px;
}

.item-drawer__worklog-user {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 3px;
}

.item-drawer__worklog-user svg {
  flex: none;
  font-size: 12px;
}

.item-drawer__worklog-head strong {
  margin-left: auto;
  color: var(--item-accent);
  font-size: 11.5px;
  font-weight: 650;
}

.item-drawer__worklog-note {
  margin: 5px 0 0;
  color: var(--th-ink-soft);
  font-size: 12px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
</style>
