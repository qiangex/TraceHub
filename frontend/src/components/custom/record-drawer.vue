<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import { useLoading } from '@sa/hooks';

import { CLOSED_STATUSES, ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatLocator, libraryRelationLabel } from '@/constants/library';
import {
  daysFromToday,
  formatDateTime,
  formatDateTimeSeconds,
  formatWorklogTime
} from '@/utils/common';
import { fetchItemDetail, fetchItemLibraryLinks, fetchWorklogs } from '@/service/api';

defineOptions({
  name: 'RecordDrawer'
});

const props = defineProps<{ itemId: number | null }>();
const visible = defineModel<boolean>('visible', { required: true });

const router = useRouter();
const { loading, startLoading, endLoading } = useLoading();
const item = ref<Api.Item.Detail | null>(null);
const worklogs = ref<Api.Worklog.Item[]>([]);
const libraryLinks = ref<Api.Library.Link[]>([]);
const activeTab = ref<'content' | 'worklog' | 'library' | 'followup'>('content');

const DRAWER_TABS = [
  { key: 'content', label: '内容', icon: 'mdi:text-box-outline' },
  { key: 'worklog', label: '工时', icon: 'mdi:clock-edit-outline' },
  { key: 'library', label: '资料', icon: 'mdi:bookshelf' },
  { key: 'followup', label: '跟进', icon: 'mdi:timeline-clock-outline' }
] as const;

const AI_SOURCE_LABELS: Record<string, string> = {
  rule: '规则解析',
  llm: '大模型解析'
};

const AI_SIGNAL_LABELS: Record<string, string> = {
  type: '记录类型',
  priority: '优先级',
  due_date: '截止日期',
  project: '项目',
  assignee: '负责人',
  tags: '标签',
  llm: '大模型'
};

const typeLabel = computed(() => (item.value ? labelOf(ITEM_TYPES, item.value.type) : ''));
const typeColor = computed(() => (item.value ? colorOf(ITEM_TYPES, item.value.type) : ''));
const drawerStyle = computed<Record<string, string>>(() => ({
  '--record-accent': typeColor.value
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

  if (!target?.due_date || CLOSED_STATUSES.includes(target.status)) return null;

  const days = daysFromToday(target.due_date);

  if (days === null) return null;
  if (days < 0) return { label: `逾期 ${Math.abs(days)} 天`, tone: 'danger' };
  if (days === 0) return { label: '今天截止', tone: 'warn' };
  if (days <= 3) return { label: `还剩 ${days} 天`, tone: 'warn' };

  return null;
});
const recordContent = computed(() => item.value?.description || item.value?.raw_text || '');
const rawText = computed(() => {
  const raw = item.value?.raw_text?.trim();

  if (!raw || raw === item.value?.description?.trim()) return '';

  return raw;
});
const aiMeta = computed(() => item.value?.ai_meta ?? null);
const aiSource = computed(() => {
  const source = aiMeta.value?.source;
  return typeof source === 'string' ? source : null;
});
const aiSourceLabel = computed(() => {
  if (!aiSource.value) return '未记录来源';
  return AI_SOURCE_LABELS[aiSource.value] ?? aiSource.value;
});
const aiConfidence = computed(() => {
  const value = Number(aiMeta.value?.confidence);
  return Number.isFinite(value) ? Math.round(value * 100) : null;
});
const aiSignals = computed(() => {
  const matched = aiMeta.value?.matched;

  if (!Array.isArray(matched)) return [];

  return matched
    .filter((signal): signal is string => typeof signal === 'string')
    .map(signal => AI_SIGNAL_LABELS[signal] ?? signal);
});

let requestSeq = 0;

function sizeInKb(size: number) {
  return `${Math.max(1, Math.round(size / 1024))} KB`;
}

function formatDays(value?: number | null) {
  return value === null || value === undefined ? '-' : `${value} 人天`;
}

/** 详情页仍保留完整编辑能力，抽屉只做快速核对，需要深操作时在新标签页打开。 */
function openDetailPage() {
  if (!item.value) return;

  const { href } = router.resolve({ name: 'item', params: { id: item.value.id } });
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
        <div class="record-drawer__title">
          <span>记录详情</span>
          <span class="record-drawer__title-hint">快速核对</span>
        </div>
      </template>

      <div class="record-drawer">
        <div v-if="item" class="record-drawer__layout" :style="drawerStyle">
          <header class="record-drawer__hero">
            <div class="record-drawer__eyebrow">
              <span
                class="record-drawer__type"
                :style="{ color: typeColor, background: `${typeColor}14` }"
              >
                {{ typeLabel }}
              </span>
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                v-for="tag in item.tags"
                :key="tag.id"
                class="record-drawer__tag"
                :style="{ color: tag.color, borderColor: `${tag.color}4d`, background: `${tag.color}0d` }"
              >
                {{ tag.name }}
              </span>
              <span class="record-drawer__code">{{ item.code }}</span>
            </div>

            <h2 class="record-drawer__heading">{{ item.title }}</h2>

            <div class="record-drawer__meta">
              <span class="record-drawer__meta-item">
                <SvgIcon icon="mdi:folder-outline" />
                {{ item.project?.name ?? '未归类' }}
              </span>
              <span class="record-drawer__meta-item">
                <SvgIcon icon="mdi:account-outline" />
                {{ item.assignee?.display_name ?? '未指派' }}
              </span>
              <span class="record-drawer__meta-item">
                <SvgIcon icon="mdi:calendar-outline" />
                {{ item.due_date ?? '无截止日期' }}
              </span>
              <span
                v-if="dueState"
                class="record-drawer__due-flag"
                :class="`record-drawer__due-flag--${dueState.tone}`"
              >
                <SvgIcon icon="mdi:calendar-alert-outline" />
                {{ dueState.label }}
              </span>
              <span class="record-drawer__updated">
                <SvgIcon icon="mdi:clock-outline" />
                {{ formatDateTime(item.last_activity_at) }} 更新
              </span>
            </div>
          </header>

          <nav class="record-drawer__tabs" role="tablist" aria-label="记录详情分区">
            <button
              v-for="tab in DRAWER_TABS"
              :id="`record-drawer-tab-${tab.key}`"
              :key="tab.key"
              type="button"
              role="tab"
              class="record-drawer__tab"
              :class="{ 'is-active': activeTab === tab.key }"
              :aria-selected="activeTab === tab.key"
              :aria-controls="`record-drawer-pane-${tab.key}`"
              @click="activeTab = tab.key"
            >
              <SvgIcon :icon="tab.icon" />
              <span>{{ tab.label }}</span>
              <small v-if="tabCounts[tab.key]">{{ tabCounts[tab.key] }}</small>
            </button>
          </nav>

          <div class="record-drawer__panes">
            <section
              v-show="activeTab === 'content'"
              id="record-drawer-pane-content"
              class="record-drawer__pane"
              role="tabpanel"
              aria-labelledby="record-drawer-tab-content"
            >
              <section class="record-drawer__section">
                <div class="record-drawer__section-head">
                  <h3>记录信息</h3>
                  <span>只读</span>
                </div>
                <dl class="record-drawer__facts">
                  <div>
                    <dt>所属部门</dt>
                    <dd>{{ item.dept_name ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>提出人</dt>
                    <dd>{{ item.reporter?.display_name ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>截止日期</dt>
                    <dd class="tabular-nums">{{ item.due_date ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>完成时间</dt>
                    <dd class="tabular-nums">{{ formatDateTime(item.completed_at) }}</dd>
                  </div>
                  <div>
                    <dt>估点</dt>
                    <dd class="tabular-nums">{{ formatDays(item.estimated_days) }}</dd>
                  </div>
                  <div>
                    <dt>已报工时</dt>
                    <dd class="tabular-nums">{{ formatDays(item.actual_days) }}</dd>
                  </div>
                  <div>
                    <dt>来源</dt>
                    <dd>{{ item.source ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>创建时间</dt>
                    <dd class="tabular-nums">{{ formatDateTime(item.created_at) }}</dd>
                  </div>
                  <div>
                    <dt>最后活动</dt>
                    <dd class="tabular-nums">{{ formatDateTime(item.last_activity_at) }}</dd>
                  </div>
                </dl>
              </section>

              <section class="record-drawer__section">
                <div class="record-drawer__section-head">
                  <h3>记录内容</h3>
                  <span>{{ recordContent.length }} 字</span>
                </div>
                <MarkdownBlock v-if="recordContent" :source="recordContent" />
                <p v-else class="record-drawer__empty-copy">没有填写记录内容</p>

                <details v-if="rawText" class="record-drawer__raw" open>
                  <summary>
                    <span class="record-drawer__raw-title">
                      <SvgIcon icon="mdi:text-box-outline" />
                      录入原文
                    </span>
                    <span class="record-drawer__raw-toggle">
                      {{ rawText.length }} 字
                      <SvgIcon icon="mdi:chevron-right" class="record-drawer__raw-chevron" />
                    </span>
                  </summary>
                  <blockquote>{{ rawText }}</blockquote>
                </details>
              </section>

              <section v-if="aiMeta" class="record-drawer__ai">
                <div class="record-drawer__ai-head">
                  <SvgIcon icon="mdi:creation-outline" />
                  <span class="record-drawer__ai-label">AI 解析</span>
                  <span>{{ aiSourceLabel }}</span>
                  <span v-if="aiConfidence !== null">· 置信度 {{ aiConfidence }}%</span>
                </div>
                <div v-if="aiSignals.length" class="record-drawer__ai-signals">
                  <span v-for="signal in aiSignals" :key="signal">{{ signal }}</span>
                </div>
                <p v-else class="record-drawer__ai-empty">未记录命中的解析信号</p>
              </section>
            </section>

            <section
              v-show="activeTab === 'worklog'"
              id="record-drawer-pane-worklog"
              class="record-drawer__pane"
              role="tabpanel"
              aria-labelledby="record-drawer-tab-worklog"
            >
              <dl class="record-drawer__stats">
                <div>
                  <dt>估点</dt>
                  <dd class="tabular-nums">{{ formatDays(item.estimated_days) }}</dd>
                </div>
                <div>
                  <dt>已报工时</dt>
                  <dd class="tabular-nums record-drawer__accent">{{ formatDays(item.actual_days) }}</dd>
                </div>
                <div>
                  <dt>工时笔数</dt>
                  <dd class="tabular-nums">{{ item.worklog_count }} 笔</dd>
                </div>
              </dl>

              <section class="record-drawer__section">
                <div class="record-drawer__section-head">
                  <h3>工时明细</h3>
                  <span>{{ worklogs.length }} / {{ item.worklog_count }} 笔</span>
                </div>
                <ul v-if="worklogs.length" class="record-drawer__worklogs">
                  <li v-for="worklog in worklogs" :key="worklog.id">
                    <div class="record-drawer__worklog-head">
                      <span
                        class="tabular-nums"
                        :title="`录入 ${formatDateTimeSeconds(worklog.created_at)}`"
                      >
                        {{ formatWorklogTime(worklog.work_date, worklog.created_at) }}
                      </span>
                      <span class="record-drawer__worklog-user">
                        <SvgIcon icon="mdi:account-outline" />
                        {{ worklog.user?.display_name ?? '未知成员' }}
                      </span>
                      <strong class="tabular-nums">{{ worklog.days }} 人天</strong>
                    </div>
                    <p v-if="worklog.note || worklog.content" class="record-drawer__worklog-note">
                      {{ worklog.note || worklog.content }}
                    </p>
                  </li>
                </ul>
                <div v-else class="record-drawer__empty-state record-drawer__empty-state--compact">
                  <SvgIcon icon="mdi:clock-outline" />
                  <span>暂无工时记录</span>
                </div>
              </section>
            </section>

            <section
              v-show="activeTab === 'library'"
              id="record-drawer-pane-library"
              class="record-drawer__pane"
              role="tabpanel"
              aria-labelledby="record-drawer-tab-library"
            >
              <section v-if="libraryLinks.length" class="record-drawer__section">
                <div class="record-drawer__section-head">
                  <h3>关联资料</h3>
                  <span>{{ libraryLinks.length }} 份</span>
                </div>
                <ul class="record-drawer__links">
                  <li v-for="link in libraryLinks" :key="link.id">
                    <span class="record-drawer__link-icon">
                      <SvgIcon icon="mdi:file-document-outline" />
                    </span>
                    <div class="record-drawer__link-body">
                      <div class="record-drawer__link-title">{{ link.document?.title ?? '未命名资料' }}</div>
                      <p class="record-drawer__link-meta">
                        {{ link.document?.project?.name ?? '未归类项目' }}
                        · V{{ link.version?.version_no ?? '?' }}
                        · {{ libraryRelationLabel(link.relation_type) }}
                        <template v-if="formatLocator(link.locator)"> · {{ formatLocator(link.locator) }}</template>
                      </p>
                      <p v-if="link.note" class="record-drawer__link-note">{{ link.note }}</p>
                      <blockquote v-if="link.quote" class="record-drawer__link-quote">{{ link.quote }}</blockquote>
                    </div>
                  </li>
                </ul>
              </section>

              <section v-if="item.attachments.length" class="record-drawer__section">
                <div class="record-drawer__section-head">
                  <h3>附件</h3>
                  <span>{{ item.attachments.length }} 个</span>
                </div>
                <ul class="record-drawer__attachments">
                  <li v-for="file in item.attachments" :key="file.id">
                    <span class="record-drawer__attachment-icon">
                      <SvgIcon icon="mdi:paperclip" />
                    </span>
                    <div class="record-drawer__attachment-body">
                      <a :href="file.url" target="_blank" rel="noopener noreferrer">{{ file.filename }}</a>
                      <p>
                        {{ sizeInKb(file.size) }}
                        <template v-if="file.uploader"> · {{ file.uploader.display_name }}</template>
                        · {{ formatDateTime(file.created_at) }}
                      </p>
                    </div>
                  </li>
                </ul>
              </section>

              <div
                v-if="!libraryLinks.length && !item.attachments.length"
                class="record-drawer__empty-state"
              >
                <SvgIcon icon="mdi:bookshelf" />
                <span>暂无关联资料或附件</span>
              </div>
            </section>

            <section
              v-show="activeTab === 'followup'"
              id="record-drawer-pane-followup"
              class="record-drawer__pane"
              role="tabpanel"
              aria-labelledby="record-drawer-tab-followup"
            >
              <section class="record-drawer__section">
                <div class="record-drawer__section-head">
                  <h3>跟进记录</h3>
                  <span>{{ item.logs.length }} 条</span>
                </div>
                <div v-if="item.logs.length" class="record-drawer__timeline">
                  <ItemTimeline :logs="item.logs" />
                </div>
                <div v-else class="record-drawer__empty-state">
                  <SvgIcon icon="mdi:timeline-clock-outline" />
                  <span>暂无跟进记录</span>
                </div>
              </section>
            </section>
          </div>
        </div>

        <div v-else class="record-drawer__state">
          <NSpin v-if="loading" size="small" />
          <NEmpty v-else description="暂时没有拿到记录详情" />
        </div>
      </div>

      <template #footer>
        <div class="record-drawer__footer">
          <span class="record-drawer__footer-hint">只读预览 · 编辑请打开完整详情</span>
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
.record-drawer__title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  color: var(--th-ink);
  font-size: 15px;
  font-weight: 600;
}

.record-drawer__title-hint {
  color: var(--th-muted);
  font-size: 10.5px;
  font-weight: 400;
}

.record-drawer {
  height: 100%;
  min-height: 0;
  background: var(--th-panel);
}

.record-drawer__layout {
  display: flex;
  height: 100%;
  min-height: 0;
  flex-direction: column;
}

.record-drawer__hero {
  position: relative;
  flex: none;
  overflow: hidden;
  border-bottom: 1px solid var(--th-line);
  padding: 16px 20px 15px 23px;
  background:
    radial-gradient(
      360px 120px at 96% -35%,
      color-mix(in srgb, var(--record-accent) 9%, transparent),
      transparent 74%
    ),
    linear-gradient(
      118deg,
      color-mix(in srgb, var(--record-accent) 4%, var(--th-panel)) 0%,
      var(--th-panel) 42%,
      var(--th-panel) 100%
    );
}

.record-drawer__hero::before {
  position: absolute;
  top: 16px;
  bottom: 16px;
  left: 0;
  width: 3px;
  border-radius: 0 3px 3px 0;
  background: var(--record-accent);
  content: '';
}

.record-drawer__eyebrow {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
}

.record-drawer__type,
.record-drawer__tag {
  display: inline-flex;
  min-height: 21px;
  align-items: center;
  border-radius: 999px;
  padding: 0 8px;
  font-size: 11px;
  line-height: 19px;
}

.record-drawer__type {
  font-weight: 600;
}

.record-drawer__tag {
  border: 1px solid;
}

.record-drawer__code {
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

.record-drawer__heading {
  margin: 8px 0 0;
  color: var(--th-ink);
  font-size: 19px;
  font-weight: 650;
  letter-spacing: -0.02em;
  line-height: 1.42;
  overflow-wrap: anywhere;
  text-wrap: pretty;
}

.record-drawer__meta {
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

.record-drawer__meta-item,
.record-drawer__due-flag,
.record-drawer__updated {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 4px;
}

.record-drawer__meta-item {
  overflow-wrap: anywhere;
}

.record-drawer__meta-item svg,
.record-drawer__due-flag svg,
.record-drawer__updated svg {
  flex: none;
  font-size: 13px;
}

.record-drawer__due-flag {
  padding: 1px 7px;
  border-radius: 999px;
  font-weight: 600;
}

.record-drawer__due-flag--danger {
  background: var(--th-danger-soft);
  color: var(--th-danger);
}

.record-drawer__due-flag--warn {
  background: var(--th-warn-soft);
  color: var(--th-warn);
}

.record-drawer__updated {
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}

.record-drawer__tabs {
  display: grid;
  flex: none;
  gap: 3px;
  border-bottom: 1px solid var(--th-line);
  padding: 6px 10px;
  background: color-mix(in srgb, var(--th-sunken) 46%, var(--th-panel));
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.record-drawer__tab {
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

.record-drawer__tab svg {
  flex: none;
  font-size: 14px;
}

.record-drawer__tab small {
  border-radius: 999px;
  padding: 0 5px;
  background: color-mix(in srgb, var(--th-muted) 9%, transparent);
  font-size: 9px;
  font-variant-numeric: tabular-nums;
  line-height: 15px;
}

.record-drawer__tab:hover {
  color: var(--th-ink-soft);
}

.record-drawer__tab.is-active {
  border-color: color-mix(in srgb, var(--record-accent) 18%, var(--th-line));
  background: var(--th-panel);
  box-shadow: 0 1px 2px rgb(15 27 45 / 0.04);
  color: var(--record-accent);
  font-weight: 600;
}

.record-drawer__tab.is-active small {
  background: color-mix(in srgb, var(--record-accent) 10%, transparent);
  color: var(--record-accent);
}

.record-drawer__panes {
  min-height: 0;
  flex: 1;
  overflow: hidden;
}

.record-drawer__pane {
  height: 100%;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 20px 24px;
  scrollbar-color: var(--th-line-strong) transparent;
  scrollbar-width: thin;
}

.record-drawer__section + .record-drawer__section {
  margin-top: 18px;
}

.record-drawer__section-head {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.record-drawer__section-head h3 {
  margin: 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
  letter-spacing: -0.01em;
  line-height: 1.4;
}

.record-drawer__section-head span {
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  line-height: 1.4;
}

.record-drawer__facts {
  display: grid;
  gap: 0 18px;
  margin: 0;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 2px 14px;
  background: var(--th-sunken);
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.record-drawer__facts > div {
  min-width: 0;
  border-bottom: 1px dashed var(--th-line);
  padding: 8px 0;
}

.record-drawer__facts > div:nth-last-child(-n + 3) {
  border-bottom: 0;
}

.record-drawer__facts dt,
.record-drawer__stats dt {
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.45;
}

.record-drawer__facts dd {
  min-width: 0;
  margin: 2px 0 0;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.record-drawer__pane :deep(.md-body) {
  font-size: 12.5px;
  line-height: 1.7;
}

.record-drawer__empty-copy {
  margin: 0;
  border: 1px dashed var(--th-line-strong);
  border-radius: 8px;
  padding: 12px 14px;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 12.5px;
  line-height: 1.65;
}

.record-drawer__raw {
  margin-top: 14px;
  border-top: 1px solid var(--th-line);
}

.record-drawer__raw summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 2px 7px;
  color: var(--th-ink-soft);
  cursor: pointer;
  list-style: none;
  user-select: none;
}

.record-drawer__raw summary::-webkit-details-marker {
  display: none;
}

.record-drawer__raw-title,
.record-drawer__raw-toggle {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.record-drawer__raw-title {
  font-size: 11.5px;
  font-weight: 600;
}

.record-drawer__raw-title svg {
  color: var(--record-accent);
  font-size: 14px;
}

.record-drawer__raw-toggle {
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
}

.record-drawer__raw-chevron {
  font-size: 13px;
  transition: transform 150ms ease;
}

.record-drawer__raw[open] .record-drawer__raw-chevron {
  transform: rotate(90deg);
}

.record-drawer__raw blockquote {
  max-height: 260px;
  margin: 0;
  overflow-y: auto;
  border: 1px solid var(--th-line);
  border-left: 3px solid color-mix(in srgb, var(--record-accent) 50%, var(--th-line));
  border-radius: 0 7px 7px 0;
  padding: 11px 13px;
  background: var(--th-sunken);
  color: var(--th-muted);
  font-size: 12px;
  line-height: 1.7;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.record-drawer__ai {
  margin-top: 16px;
  border: 1px solid var(--th-line);
  border-radius: 9px;
  padding: 10px 12px;
  background: color-mix(in srgb, var(--th-sunken) 66%, var(--th-panel));
}

.record-drawer__ai-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 5px;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

.record-drawer__ai-head svg {
  color: var(--record-accent);
  font-size: 13px;
}

.record-drawer__ai-label {
  color: var(--th-ink-soft);
  font-weight: 600;
}

.record-drawer__ai-signals {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 7px;
}

.record-drawer__ai-signals span {
  border: 1px solid var(--th-line);
  border-radius: 999px;
  padding: 1px 7px;
  background: var(--th-panel);
  color: var(--th-ink-soft);
  font-size: 10.5px;
  line-height: 17px;
}

.record-drawer__ai-empty {
  margin: 5px 0 0;
  color: var(--th-muted);
  font-size: 11px;
  line-height: 1.5;
}

.record-drawer__stats {
  display: grid;
  gap: 10px;
  margin: 0 0 18px;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 10px 14px;
  background: var(--th-sunken);
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.record-drawer__stats > div {
  min-width: 0;
  padding-left: 12px;
  border-left: 1px solid var(--th-line);
}

.record-drawer__stats > div:first-child {
  border-left: 0;
  padding-left: 0;
}

.record-drawer__stats dd {
  margin: 2px 0 0;
  color: var(--th-ink);
  font-size: 14px;
  font-weight: 650;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.record-drawer__accent {
  color: var(--record-accent) !important;
}

.record-drawer__worklogs,
.record-drawer__links,
.record-drawer__attachments {
  margin: 0;
  overflow: hidden;
  border: 1px solid var(--th-line);
  border-radius: 10px;
  padding: 0;
  list-style: none;
}

.record-drawer__worklogs li,
.record-drawer__links li,
.record-drawer__attachments li {
  min-width: 0;
  padding: 10px 12px;
}

.record-drawer__worklogs li + li,
.record-drawer__links li + li,
.record-drawer__attachments li + li {
  border-top: 1px solid var(--th-line);
}

.record-drawer__worklog-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 9px;
  color: var(--th-muted);
  font-size: 10.5px;
}

.record-drawer__worklog-user {
  display: inline-flex;
  min-width: 0;
  align-items: center;
  gap: 3px;
}

.record-drawer__worklog-user svg {
  flex: none;
  font-size: 12px;
}

.record-drawer__worklog-head strong {
  margin-left: auto;
  color: var(--record-accent);
  font-size: 11.5px;
  font-weight: 650;
}

.record-drawer__worklog-note {
  margin: 5px 0 0;
  color: var(--th-ink-soft);
  font-size: 12px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.record-drawer__links li,
.record-drawer__attachments li {
  display: flex;
  align-items: flex-start;
  gap: 9px;
}

.record-drawer__link-icon,
.record-drawer__attachment-icon {
  display: grid;
  width: 30px;
  height: 32px;
  flex: 0 0 30px;
  place-items: center;
  border-radius: 8px;
  background: color-mix(in srgb, #0e9384 9%, var(--th-panel));
  color: #0e9384;
  font-size: 15px;
}

.record-drawer__attachment-icon {
  background: color-mix(in srgb, var(--th-muted) 8%, var(--th-panel));
  color: var(--th-muted);
}

.dark .record-drawer__link-icon {
  background: rgb(79 209 197 / 0.1);
  color: #4fd1c5;
}

.record-drawer__link-body,
.record-drawer__attachment-body {
  min-width: 0;
  flex: 1;
}

.record-drawer__link-title {
  color: var(--th-ink);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.5;
  overflow-wrap: anywhere;
}

.record-drawer__link-meta,
.record-drawer__link-note {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}

.record-drawer__link-note {
  color: var(--th-ink-soft);
  font-size: 11.5px;
}

.record-drawer__link-quote {
  margin: 6px 0 0;
  border-left: 2px solid color-mix(in srgb, #0e9384 40%, var(--th-line));
  border-radius: 0 6px 6px 0;
  padding: 6px 9px;
  background: var(--th-sunken);
  color: var(--th-ink-soft);
  font-size: 11.5px;
  line-height: 1.6;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.record-drawer__attachment-body a {
  display: block;
  overflow: hidden;
  color: var(--th-ink-soft);
  font-size: 12.5px;
  line-height: 1.5;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.record-drawer__attachment-body a:hover {
  color: rgb(var(--primary-color));
  text-decoration: underline;
}

.record-drawer__attachment-body p {
  margin: 3px 0 0;
  color: var(--th-muted);
  font-size: 10.5px;
  font-variant-numeric: tabular-nums;
  line-height: 1.5;
}

.record-drawer__timeline {
  border: 1px solid var(--th-line);
  border-radius: 9px;
  padding: 12px;
}

.record-drawer__empty-state {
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

.record-drawer__empty-state svg {
  font-size: 26px;
  opacity: 0.65;
}

.record-drawer__empty-state--compact {
  min-height: 0;
  padding: 22px 16px;
}

.record-drawer__state {
  display: grid;
  height: 100%;
  min-height: 280px;
  place-items: center;
}

.record-drawer__footer {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.record-drawer__footer-hint {
  color: var(--th-muted);
  font-size: 10.5px;
  line-height: 1.5;
}

@media (max-width: 720px) {
  .record-drawer__facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .record-drawer__facts > div:nth-last-child(-n + 3) {
    border-bottom: 1px dashed var(--th-line);
  }

  .record-drawer__facts > div:nth-last-child(-n + 2) {
    border-bottom: 0;
  }

  .record-drawer__updated {
    margin-left: 0;
  }
}
</style>
