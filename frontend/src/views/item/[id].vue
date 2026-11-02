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
 * 左栏是"这条记录本身"，右栏是属性与附件；状态流转放在页头，
 * 处理一条记录的路径是从上往下一条直线，不用来回找入口。
 */
const route = useRoute();
const router = useRouter();
const { hasMenuAccess } = useAuth();
const { loading, startLoading, endLoading } = useLoading();
const { bool: formVisible, setTrue: openForm } = useBoolean();

const item = ref<Api.Item.Detail | null>(null);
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
  startLoading();
  try {
    const { data } = await fetchItemDetail(itemId.value);

    if (sequence !== requestSequence) return;

    item.value = data ?? null;
  } finally {
    if (sequence === requestSequence) endLoading();
  }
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
  if (itemId.value) load();
});

onMounted(load);
</script>

<template>
  <NSpin :show="loading">
    <div v-if="item" class="record-detail-page" :style="pageStyle">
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
                <SvgIcon icon="mdi:clock-outline" />
                {{ formatDateTime(item.last_activity_at) }} 更新
              </span>
              <span v-if="dueState" class="record-meta__flag" :class="`record-meta__flag--${dueState.tone}`">
                <SvgIcon icon="mdi:calendar-alert-outline" />
                {{ dueState.label }}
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
                  :title="`AI 解析来源：${item.ai_meta.source ?? '未知'}`"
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
                <span>来源：{{ item.ai_meta.source ?? '未记录' }}</span>
                <span>创建：{{ formatDateTime(item.created_at) }}</span>
              </div>
            </div>

            <ItemLogPanel :item-id="item.id" :logs="item.logs" @changed="load" />
          </section>
        </main>

        <aside class="record-rail">
          <section class="card record-panel">
            <div class="record-panel__section record-properties">
              <div class="record-section__head">
                <h2 class="record-section__title">记录属性</h2>
              </div>
              <dl class="record-property-list">
                <div>
                  <dt>项目</dt>
                  <dd>{{ item.project?.name ?? '未归类' }}</dd>
                </div>
                <div>
                  <dt>负责人</dt>
                  <dd>{{ item.assignee?.display_name ?? '未指派' }}</dd>
                </div>
                <div>
                  <dt>提出人</dt>
                  <dd>{{ item.reporter?.display_name ?? '-' }}</dd>
                </div>
                <div>
                  <dt>截止日期</dt>
                  <dd class="tabular">{{ item.due_date ?? '-' }}</dd>
                </div>
                <div>
                  <dt>完成时间</dt>
                  <dd class="tabular">{{ formatDateTime(item.completed_at) }}</dd>
                </div>
                <div>
                  <dt>来源</dt>
                  <dd>{{ item.source ?? '-' }}</dd>
                </div>
                <div>
                  <dt>外部编号</dt>
                  <dd>{{ item.external_ref ?? '-' }}</dd>
                </div>
              </dl>
            </div>

            <div class="record-context-scroll">
              <ItemWorklogPanel :item-id="item.id" :estimated-days="item.estimated_days" @changed="load" />
              <ItemLibraryPanel
                :item-id="item.id"
                :can-manage="canManageLibraryLinks"
                @changed="load"
              />
              <ItemAttachmentPanel :item-id="item.id" :attachments="item.attachments" @changed="load" />
            </div>
          </section>
        </aside>
      </div>

      <ItemFormDialog v-if="canManageItem" v-model:visible="formVisible" :item="item" @saved="load" />
    </div>
  </NSpin>
</template>

<style src="./modules/item-detail.css"></style>
