<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useBoolean, useLoading } from '@sa/hooks';
import {
  CLOSED_STATUSES,
  ITEM_STATUSES,
  ITEM_TYPES,
  colorOf,
  labelOf
} from '@/constants/business';
import { LIBRARY_WRITE_MENU_KEYS, RECORD_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { useAuth } from '@/hooks/business/auth';
import { daysFromToday, formatDateTime } from '@/utils/common';
import { changeItemStatus, deleteItem, fetchItemDetail } from '@/service/api';
import ItemAttachmentPanel from './modules/item-attachment-panel.vue';
import ItemLibraryPanel from './modules/item-library-panel.vue';
import ItemLogPanel from './modules/item-log-panel.vue';
import ItemWorklogPanel from './modules/item-worklog-panel.vue';

/**
 * 记录详情：一条记录的全部信息、跟进时间线和附件。
 *
 * 左栏是"这条记录本身"，右栏用标签页收纳属性、工时、资料与附件；
 * 状态流转和编辑入口收进页头，避免再占一条重复的信息栏。
 */
const route = useRoute();
const router = useRouter();
const { hasMenuAccess } = useAuth();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const item = ref<Api.Item.Detail | null>(null);
const loadError = ref<'not-found' | 'error' | null>(null);
const railTab = ref<'properties' | 'worklog' | 'library' | 'attachment'>('properties');
const AI_SOURCE_LABELS: Record<string, string> = {
  rule: '规则解析',
  llm: '大模型解析',
  rule_llm_failed: '规则解析（大模型失败）'
};
const RAIL_TABS = [
  { key: 'properties', label: '属性', icon: 'mdi:information-outline', count: null },
  { key: 'worklog', label: '工时', icon: 'mdi:clock-edit-outline', count: 'worklog' },
  { key: 'library', label: '资料', icon: 'mdi:bookshelf', count: null },
  { key: 'attachment', label: '附件', icon: 'mdi:paperclip', count: 'attachment' }
] as const;
const canManageItem = computed(() => hasMenuAccess(RECORD_WRITE_MENU_KEYS));
const canManageLibraryLinks = computed(() => hasMenuAccess(LIBRARY_WRITE_MENU_KEYS));
let requestSequence = 0;

const itemId = computed(() => Number(route.params.id));
const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));
const typeColor = computed(() =>
  item.value ? colorOf(ITEM_TYPES, item.value.type, 'var(--th-muted)') : 'var(--th-muted)'
);
const pageStyle = computed<Record<string, string>>(() => ({
  '--record-accent': typeColor.value,
  '--record-accent-soft': `${typeColor.value}16`
}));
const recordContent = computed(() => item.value?.description || item.value?.raw_text || '');
const aiSourceLabel = computed(() => {
  const source = item.value?.ai_meta?.source;

  if (typeof source !== 'string' || !source) return '未记录';
  return AI_SOURCE_LABELS[source] ?? source;
});
const dueState = computed(() => {
  const target = item.value;

  if (!target?.due_date || CLOSED_STATUSES.includes(target.status)) return null;

  const days = daysFromToday(target.due_date);

  if (days === null) return null;
  if (days < 0) return { label: `已逾期 ${Math.abs(days)} 天`, tone: 'danger' };
  if (days === 0) return { label: '今天截止', tone: 'warn' };
  if (days <= 3) return { label: `还剩 ${days} 天`, tone: 'warn' };

  return null;
});

async function load() {
  const sequence = ++requestSequence;
  loadError.value = null;

  if (!Number.isInteger(itemId.value) || itemId.value <= 0) {
    item.value = null;
    loadError.value = 'not-found';
    return;
  }

  startLoading();
  try {
    const { data, error, response } = await fetchItemDetail(itemId.value);

    if (sequence !== requestSequence) return;

    if (error) {
      item.value = null;
      loadError.value = response?.status === 404 ? 'not-found' : 'error';
      return;
    }

    item.value = data ?? null;
    if (!data) loadError.value = 'not-found';
  } finally {
    if (sequence === requestSequence) endLoading();
  }
}

function backToList() {
  router.push({ name: 'records_ledger' });
}

async function applyStatus(value: Api.Item.Status) {
  const target = item.value;

  if (!target) return;

  const { data } = await changeItemStatus(target.id, value);

  if (!data) return;

  item.value = data;
  window.$message?.success('状态已更新');
}

function changeStatus(value: Api.Item.Status) {
  const target = item.value;

  if (!target || !value || value === target.status) return;

  window.$dialog?.warning({
    title: '确认修改状态',
    content: `确认将 ${target.code} 从「${labelOf(ITEM_STATUSES, target.status)}」改为「${labelOf(ITEM_STATUSES, value)}」？`,
    positiveText: '确认修改',
    negativeText: '取消',
    onPositiveClick: async () => {
      await applyStatus(value);
    }
  });
}

function remove() {
  const target = item.value;

  if (!target) return;

  window.$dialog?.warning({
    title: '删除记录',
    content: `确认删除 ${target.code}？可以稍后从回收站恢复。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteItem(target.id);

      if (error) return;

      window.$message?.success('已移入回收站');
      router.push({ name: 'records_ledger' });
    }
  });
}

watch(itemId, () => {
  item.value = null;
  loadError.value = null;
  if (itemId.value) load();
});

onMounted(load);
</script>

<template>
  <NSpin :show="loading">
    <PageError
      v-if="loadError"
      :title="loadError === 'not-found' ? '记录不存在或已删除' : '记录加载失败'"
      :message="
        loadError === 'not-found'
          ? '这条记录可能已被移入回收站，或链接中的编号有误。'
          : '请检查网络连接或后端服务后重试。'
      "
      :retry-text="loadError === 'not-found' ? '重新加载' : '重试'"
      :tone="loadError === 'not-found' ? 'warning' : 'danger'"
      @retry="load"
    >
      <NButton size="small" @click="backToList">返回台账</NButton>
    </PageError>

    <div v-else-if="item" class="record-detail-page" :style="pageStyle">
      <header class="card record-hero">
        <div class="record-hero__head">
          <div class="record-identity">
            <div class="record-eyebrow">
              <span class="record-code">{{ item.code }}</span>
              <span class="record-type-chip">{{ labelOf(ITEM_TYPES, item.type) }}</span>
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                v-for="tag in item.tags"
                :key="tag.id"
                class="record-tag"
                :style="{ color: tag.color, borderColor: `${tag.color}4d`, background: `${tag.color}0d` }"
              >
                {{ tag.name }}
              </span>
            </div>

            <h1 class="record-title">{{ item.title }}</h1>

            <div class="record-meta">
              <span class="record-meta__item">
                <SvgIcon icon="mdi:folder-outline" />
                {{ item.project?.name ?? '未归类' }}
              </span>
              <span class="record-meta__item">
                <SvgIcon icon="mdi:account-outline" />
                {{ item.assignee?.display_name ?? '未指派' }}
              </span>
              <span class="record-meta__item">
                <SvgIcon icon="mdi:calendar-outline" />
                截止 {{ item.due_date ?? '未设置' }}
              </span>
              <span v-if="dueState" class="record-meta__flag" :class="`record-meta__flag--${dueState.tone}`">
                <SvgIcon icon="mdi:calendar-alert-outline" />
                {{ dueState.label }}
              </span>
              <span class="record-meta__updated">
                <SvgIcon icon="mdi:clock-outline" />
                {{ formatDateTime(item.last_activity_at) }} 更新
              </span>
            </div>
          </div>

          <div v-if="canManageItem" class="record-actions">
            <NSelect
              class="record-status-select"
              size="small"
              aria-label="状态"
              :value="item.status"
              :options="statusOptions"
              @update:value="changeStatus"
            />
            <NButton size="small" type="primary" @click="openForm">
              <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
              编辑记录
            </NButton>
            <NButton size="small" type="error" secondary @click="remove">
              <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
              删除
            </NButton>
          </div>
        </div>
      </header>

      <div class="record-layout">
        <main class="record-main">
          <section class="card record-panel">
            <div class="record-panel__section record-content">
              <div class="record-section__head">
                <h2 class="record-section__title">记录内容</h2>
                <span
                  v-if="item.ai_meta"
                  class="record-ai-badge"
                  :title="`AI 解析来源：${aiSourceLabel}`"
                >
                  <SvgIcon icon="mdi:creation-outline" />
                  AI 解析 {{ Math.round(Number(item.ai_meta.confidence ?? 0) * 100) }}%
                </span>
              </div>

              <MarkdownBlock v-if="recordContent" :source="recordContent" />
              <p v-else class="record-empty-copy">暂无记录内容。</p>

              <details v-if="item.raw_text" class="record-source" open>
                <summary>
                  <span class="record-source__title">
                    <SvgIcon icon="mdi:text-box-outline" />
                    录入原文
                  </span>
                  <span class="record-source__toggle">
                    {{ item.raw_text.length }} 字
                    <SvgIcon icon="mdi:chevron-right" class="record-source__chevron" />
                  </span>
                </summary>
                <blockquote>{{ item.raw_text }}</blockquote>
              </details>

              <div v-if="item.ai_meta" class="record-ai-note">
                <SvgIcon icon="mdi:robot-outline" />
                <span>来源：{{ aiSourceLabel }}</span>
                <span>创建：{{ formatDateTime(item.created_at) }}</span>
              </div>
            </div>

            <ItemLogPanel :item-id="item.id" :logs="item.logs" @changed="load" />
          </section>
        </main>

        <aside class="record-rail">
          <section class="card record-rail__card">
            <nav class="record-rail__tabs" aria-label="记录辅助信息">
              <button
                v-for="tab in RAIL_TABS"
                :key="tab.key"
                type="button"
                class="record-rail__tab"
                :class="{ 'is-active': railTab === tab.key }"
                :aria-selected="railTab === tab.key"
                @click="railTab = tab.key"
              >
                <SvgIcon :icon="tab.icon" />
                <span>{{ tab.label }}</span>
                <small v-if="tab.count === 'worklog'">{{ item.worklog_count }}</small>
                <small v-else-if="tab.count === 'attachment'">{{ item.attachments.length }}</small>
              </button>
            </nav>

            <div class="record-rail__body">
              <div v-if="railTab === 'properties'" class="record-panel__section record-properties">
                <dl class="record-property-list">
                  <div>
                    <dt>所属部门</dt>
                    <dd>{{ item.dept_name ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>提出人</dt>
                    <dd>{{ item.reporter?.display_name ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>完成时间</dt>
                    <dd class="tabular">{{ formatDateTime(item.completed_at) }}</dd>
                  </div>
                  <div>
                    <dt>实际工时</dt>
                    <dd class="tabular">{{ item.actual_days }} 人天</dd>
                  </div>
                  <div>
                    <dt>来源</dt>
                    <dd>{{ item.source ?? '-' }}</dd>
                  </div>
                  <div>
                    <dt>创建时间</dt>
                    <dd class="tabular">{{ formatDateTime(item.created_at) }}</dd>
                  </div>
                </dl>
              </div>

              <ItemWorklogPanel
                v-else-if="railTab === 'worklog'"
                :item-id="item.id"
                :estimated-days="item.estimated_days"
                @changed="load"
              />
              <ItemLibraryPanel
                v-else-if="railTab === 'library'"
                :item-id="item.id"
                :can-manage="canManageLibraryLinks"
                @changed="load"
              />
              <ItemAttachmentPanel
                v-else
                :item-id="item.id"
                :attachments="item.attachments"
                @changed="load"
              />
            </div>
          </section>
        </aside>
      </div>

      <ItemFormDialog v-if="canManageItem" v-model:visible="formVisible" :item="item" @saved="load" />
    </div>
  </NSpin>
</template>

<style src="./modules/item-detail.css"></style>
