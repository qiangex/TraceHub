<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';

import { ITEM_CLOSED_STATUSES, ITEM_TYPES } from '@/constants/item';
import { daysFromToday, formatDateTime } from '@/utils/common';
import { colorOf, labelOf } from '@/utils/option';
import { fetchItemDetail, fetchItemLibraryLinks, fetchWorklogs } from '@/service/api';
import ContentPane from './item-drawer/components/item-drawer-content-pane.vue';
import FollowupPane from './item-drawer/components/item-drawer-followup-pane.vue';
import LibraryPane from './item-drawer/components/item-drawer-library-pane.vue';
import WorklogPane from './item-drawer/components/item-drawer-worklog-pane.vue';

defineOptions({
  name: 'ItemDrawer'
});

const props = defineProps<{ itemId: number | null }>();
const visible = defineModel<boolean>('visible', { required: true });

const router = useRouter();
const { loading, startLoading, endLoading } = useLoading();
const item = ref<Api.Item.Detail | null>(null);
const worklogs = ref<Api.Worklog.ListItem[]>([]);
const libraryLinks = ref<Api.Library.Link[]>([]);
const activeTab = ref<'content' | 'worklog' | 'library' | 'followup'>('content');

const DRAWER_TABS = [
  { key: 'content', label: '内容', icon: 'mdi:text-box-outline' },
  { key: 'worklog', label: '工时', icon: 'mdi:clock-edit-outline' },
  { key: 'library', label: '资料', icon: 'mdi:bookshelf' },
  { key: 'followup', label: '跟进', icon: 'mdi:timeline-clock-outline' }
] as const;

const typeLabel = computed(() => (item.value ? labelOf(ITEM_TYPES, item.value.type) : ''));
const typeColor = computed(() => (item.value ? colorOf(ITEM_TYPES, item.value.type) : ''));
const drawerStyle = computed<Record<string, string>>(() => ({
  '--item-accent': typeColor.value
}));
const libraryTotal = computed(() => libraryLinks.value.length + (item.value?.attachments.length ?? 0));
const tabCounts = computed<Record<(typeof DRAWER_TABS)[number]['key'], number>>(() => ({
  content: 0,
  worklog: item.value?.worklog_count ?? 0,
  library: libraryTotal.value,
  followup: item.value?.logs.length ?? 0
}));
const dueState = computed(() => {
  const target = item.value;

  if (!target?.due_date || ITEM_CLOSED_STATUSES.includes(target.status)) return null;

  const days = daysFromToday(target.due_date);

  if (days === null) return null;
  if (days < 0) return { label: `逾期 ${Math.abs(days)} 天`, tone: 'danger' };
  if (days === 0) return { label: '今天截止', tone: 'warn' };
  if (days <= 3) return { label: `还剩 ${days} 天`, tone: 'warn' };

  return null;
});
let requestSeq = 0;

/** 详情页仍保留完整编辑能力，抽屉只做快速核对，需要深操作时在新标签页打开。 */
function openDetailPage() {
  if (!item.value) return;

  const { href } = router.resolve({ name: 'ledger_item', params: { id: item.value.id } });
  window.open(href, '_blank', 'noopener,noreferrer');
}

async function load(id: number) {
  const seq = ++requestSeq;
  startLoading();
  try {
    const [detailResult, worklogResult, linkResult] = await Promise.all([
      fetchItemDetail(id),
      fetchWorklogs({ item_id: id, pageSize: 200 }),
      fetchItemLibraryLinks(id)
    ]);

    if (seq !== requestSeq) return;

    if (!detailResult.error) item.value = detailResult.data ?? null;
    if (!worklogResult.error) worklogs.value = worklogResult.data?.items ?? [];
    if (!linkResult.error) libraryLinks.value = linkResult.data ?? [];
  } finally {
    if (seq === requestSeq) endLoading();
  }
}

watch([visible, () => props.itemId], ([show, id]) => {
  if (!show || !id) return;

  activeTab.value = 'content';
  item.value = null;
  worklogs.value = [];
  libraryLinks.value = [];
  load(id);
});
</script>

<template>
  <NDrawer v-model:show="visible" placement="right" width="min(860px, 100vw)">
    <NDrawerContent
      native-scrollbar
      :body-style="{ padding: 0, overflow: 'hidden' }"
      :body-content-style="{ padding: 0, height: '100%', overflow: 'hidden' }"
      closable
    >
      <template #header>
        <div class="item-drawer__title">
          <span>记录详情</span>
          <span class="item-drawer__title-hint">快速核对</span>
        </div>
      </template>

      <div class="item-drawer">
        <div v-if="item" class="item-drawer__layout" :style="drawerStyle">
          <header class="item-drawer__hero">
            <div class="item-drawer__eyebrow">
              <span
                class="item-drawer__type"
                :style="{ color: typeColor, background: `${typeColor}14` }"
              >
                {{ typeLabel }}
              </span>
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                v-for="tag in item.tags"
                :key="tag.id"
                class="item-drawer__tag"
                :style="{ color: tag.color, borderColor: `${tag.color}4d`, background: `${tag.color}0d` }"
              >
                {{ tag.name }}
              </span>
              <span class="item-drawer__code">{{ item.code }}</span>
            </div>

            <h2 class="item-drawer__heading">{{ item.title }}</h2>

            <div class="item-drawer__meta">
              <span class="item-drawer__meta-item">
                <SvgIcon icon="mdi:folder-outline" />
                {{ item.project?.name ?? '未归类' }}
              </span>
              <span class="item-drawer__meta-item">
                <SvgIcon icon="mdi:account-outline" />
                {{ item.assignee?.display_name ?? '未指派' }}
              </span>
              <span class="item-drawer__meta-item">
                <SvgIcon icon="mdi:calendar-outline" />
                {{ item.due_date ?? '无截止日期' }}
              </span>
              <span
                v-if="dueState"
                class="item-drawer__due-flag"
                :class="`item-drawer__due-flag--${dueState.tone}`"
              >
                <SvgIcon icon="mdi:calendar-alert-outline" />
                {{ dueState.label }}
              </span>
              <span class="item-drawer__updated">
                <SvgIcon icon="mdi:clock-outline" />
                {{ formatDateTime(item.last_activity_at) }} 更新
              </span>
            </div>
          </header>

          <nav class="item-drawer__tabs" role="tablist" aria-label="记录详情分区">
            <button
              v-for="tab in DRAWER_TABS"
              :id="`item-drawer-tab-${tab.key}`"
              :key="tab.key"
              type="button"
              role="tab"
              class="item-drawer__tab"
              :class="{ 'is-active': activeTab === tab.key }"
              :aria-selected="activeTab === tab.key"
              :aria-controls="`item-drawer-pane-${tab.key}`"
              @click="activeTab = tab.key"
            >
              <SvgIcon :icon="tab.icon" />
              <span>{{ tab.label }}</span>
              <small v-if="tabCounts[tab.key]">{{ tabCounts[tab.key] }}</small>
            </button>
          </nav>

          <div class="item-drawer__panes">
            <ContentPane v-show="activeTab === 'content'" :item="item" />
            <WorklogPane v-show="activeTab === 'worklog'" :item="item" :worklogs="worklogs" />
            <LibraryPane v-show="activeTab === 'library'" :item="item" :library-links="libraryLinks" />
            <FollowupPane v-show="activeTab === 'followup'" :item="item" />
          </div>
        </div>

        <div v-else class="item-drawer__state">
          <NSpin v-if="loading" size="small" />
          <NEmpty v-else description="暂时没有拿到记录详情" />
        </div>
      </div>

      <template #footer>
        <div class="item-drawer__footer">
          <span class="item-drawer__footer-hint">只读预览 · 编辑请打开完整详情</span>
          <NButton type="primary" secondary :disabled="!item" @click="openDetailPage">
            <template #icon><SvgIcon icon="mdi:open-in-new" /></template>
            打开完整详情
          </NButton>
        </div>
      </template>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.item-drawer__title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 600;
}

.item-drawer__title-hint {
  color: var(--th-muted);
  font-size: 10.5px;
  font-weight: 400;
}

.item-drawer {
  height: 100%;
  min-height: 0;
  background: var(--th-panel);
}

.item-drawer__layout {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
}

.item-drawer__hero {
  position: relative;
  flex: none;
  overflow: hidden;
  border-bottom: 1px solid var(--th-line);
  padding: 16px 20px 15px 23px;
  background:
    radial-gradient(
      360px 120px at 96% -35%,
      color-mix(in srgb, var(--item-accent) 9%, transparent),
      transparent 74%
    ),
    linear-gradient(
      118deg,
      color-mix(in srgb, var(--item-accent) 4%, var(--th-panel)) 0%,
      var(--th-panel) 42%,
      var(--th-panel) 100%
    );
}

.item-drawer__hero::before {
  position: absolute;
  top: 16px;
  bottom: 16px;
  left: 0;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--item-accent);
  content: '';
}

.item-drawer__eyebrow {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.item-drawer__type,
.item-drawer__tag {
  display: inline-flex;
  min-height: 21px;
  align-items: center;
  border-radius: 999px;
  padding: 0 8px;
  font-size: 11px;
  line-height: 19px;
}

.item-drawer__type {
  font-weight: 600;
}

.item-drawer__tag {
  border: 1px solid;
}

.item-drawer__code {
  margin-left: auto;
  padding: 1px 6px;
  border: 1px solid var(--th-line);
  border-radius: 4px;
  background: color-mix(in srgb, var(--th-panel) 82%, transparent);
  color: var(--th-muted);
  font-family: var(--font-family-mono, ui-monospace, monospace);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.035em;
  line-height: 18px;
}

.item-drawer__heading {
  margin: 8px 0 0;
  color: var(--th-ink);
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.42;
  overflow-wrap: anywhere;
  text-wrap: pretty;
}

.item-drawer__meta {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px 14px;
  margin-top: 8px;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.5;
}

.item-drawer__meta-item,
.item-drawer__due-flag,
.item-drawer__updated {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 4px;
}

.item-drawer__meta-item {
  overflow-wrap: anywhere;
}

.item-drawer__meta-item svg,
.item-drawer__due-flag svg,
.item-drawer__updated svg {
  flex: none;
  font-size: 13px;
}

.item-drawer__due-flag {
  padding: 1px 7px;
  border-radius: 999px;
  font-weight: 600;
}

.item-drawer__due-flag--danger {
  background: var(--th-danger-soft);
  color: var(--th-danger);
}

.item-drawer__due-flag--warn {
  background: var(--th-warn-soft);
  color: var(--th-warn);
}

.item-drawer__updated {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.item-drawer__tabs {
  display: grid;
  flex: none;
  gap: 3px;
  border-bottom: 1px solid var(--th-line);
  padding: 6px 10px;
  background: color-mix(in srgb, var(--th-sunken) 46%, var(--th-panel));
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.item-drawer__tab {
  display: flex;
  min-width: 0;
  height: 34px;
  align-items: center;
  justify-content: center;
  gap: 4px;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 0 6px;
  background: transparent;
  color: var(--th-muted);
  font: inherit;
  font-size: 11.5px;
  cursor: pointer;
  transition:
    color 140ms ease,
    border-color 140ms ease,
    background-color 140ms ease;
}

.item-drawer__tab svg {
  flex: none;
  font-size: 14px;
}

.item-drawer__tab small {
  border-radius: 999px;
  padding: 0 5px;
  background: color-mix(in srgb, var(--th-muted) 9%, transparent);
  font-size: 9px;
  font-variant-numeric: tabular-nums;
  line-height: 15px;
}

.item-drawer__tab:hover {
  color: var(--th-ink-soft);
}

.item-drawer__tab.is-active {
  border-color: color-mix(in srgb, var(--item-accent) 18%, var(--th-line));
  background: var(--th-panel);
  box-shadow: 0 1px 2px rgb(15 27 45 / 0.04);
  color: var(--item-accent);
  font-weight: 600;
}

.item-drawer__tab.is-active small {
  background: color-mix(in srgb, var(--item-accent) 10%, transparent);
  color: var(--item-accent);
}

.item-drawer__panes {
  min-height: 0;
  flex: 1;
  overflow: hidden;
}

.item-drawer__pane {
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 20px 24px;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.item-drawer__pane :deep(.item-drawer__section + .item-drawer__section) {
  margin-top: 18px;
}

.item-drawer__pane :deep(.item-drawer__section-head) {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.item-drawer__pane :deep(.item-drawer__section-head h3) {
  margin: 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
  letter-spacing: -0.01em;
  line-height: 1.4;
}

.item-drawer__pane :deep(.item-drawer__section-head span) {
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  line-height: 1.4;
}

.item-drawer__pane :deep(.item-drawer__empty-state) {
  display: flex;
  min-height: 150px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  border: 1px dashed var(--th-line-strong);
  border-radius: 10px;
  padding: 28px 16px;
  color: var(--th-muted);
  font-size: 12.5px;
  line-height: 1.5;
}

.item-drawer__pane :deep(.item-drawer__empty-state svg) {
  font-size: 26px;
  opacity: 0.65;
}

.item-drawer__pane :deep(.item-drawer__empty-state--compact) {
  min-height: 0;
  padding: 22px 16px;
}

.item-drawer__state {
  display: grid;
  height: 100%;
  min-height: 280px;
  place-items: center;
}

.item-drawer__footer {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.item-drawer__footer-hint {
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

@media (max-width: 720px) {
  .item-drawer__updated {
    margin-left: 0;
  }
}
</style>
