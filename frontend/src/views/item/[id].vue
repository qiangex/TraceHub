<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useBoolean, useLoading } from '@sa/hooks';
import { ITEM_STATUSES, ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { RECORD_WRITE_MENU_KEYS } from '@/constants/menu-access';
import { useAuth } from '@/hooks/business/auth';
import { formatDateTime } from '@/utils/common';
import { changeItemStatus, deleteItem, fetchItemDetail } from '@/service/api';
import ItemAttachmentPanel from './modules/item-attachment-panel.vue';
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

const itemId = computed(() => Number(route.params.id));
const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));
const typeColor = computed(() => (item.value ? colorOf(ITEM_TYPES, item.value.type) : '#64748b'));

async function load() {
  startLoading();
  try {
    const { data } = await fetchItemDetail(itemId.value);
    item.value = data ?? null;
  } finally {
    endLoading();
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
    <div class="flex flex-col">
      <template v-if="item">
        <header class="card-pad mb-16px flex flex-col gap-12px lg:flex-row lg:items-start lg:justify-between lg:gap-20px">
          <div class="min-w-0">
            <div class="mb-8px flex flex-wrap items-center gap-8px">
              <span class="font-mono text-12px tabular-nums text-muted">{{ item.code }}</span>
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                class="rd px-8px text-12px leading-19px"
                :style="{ color: typeColor, background: `${typeColor}14` }"
              >
                {{ labelOf(ITEM_TYPES, item.type) }}
              </span>
              <span
                v-for="tag in item.tags"
                :key="tag.id"
                class="rd-4px border px-6px text-12px leading-19px"
                :style="{ color: tag.color, borderColor: `${tag.color}4d` }"
              >
                {{ tag.name }}
              </span>
            </div>
            <h2 class="m-0 text-21px leading-snug font-600 text-ink">{{ item.title }}</h2>
            <p class="mt-6px mb-0 text-12px tabular-nums text-muted">
              创建于 {{ formatDateTime(item.created_at) }} · 最后更新 {{ formatDateTime(item.last_activity_at) }}
            </p>
          </div>

          <div v-if="canManageItem" class="flex shrink-0 flex-wrap items-center gap-8px">
            <div class="flex items-center gap-8px rd-8px bg-sunken px-10px py-5px">
              <span class="text-12px text-muted">状态</span>
              <NSelect class="w-120px" :value="item.status" :options="statusOptions" @update:value="changeStatus" />
            </div>
            <NButton secondary @click="openForm">编辑</NButton>
            <NButton type="error" secondary title="删除" @click="remove">
              <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
            </NButton>
          </div>
        </header>

        <div class="grid items-start gap-16px lg:grid-cols-[minmax(0,1fr)_320px]">
          <div class="flex flex-col gap-16px">
            <section class="card-pad">
              <h3 class="mt-0 mb-12px text-14px font-600 text-ink">描述</h3>
              <MarkdownBlock v-if="item.description" :source="item.description" />
              <p v-else class="m-0 text-14px text-muted">没有填写描述</p>

              <template v-if="item.raw_text">
                <h3 class="mt-20px mb-12px text-14px font-600 text-ink">录入原文</h3>
                <blockquote
                  class="m-0 rd-r-8px border-l-3 border-line bg-sunken px-14px py-10px text-13px leading-relaxed text-muted whitespace-pre-wrap"
                >
                  {{ item.raw_text }}
                </blockquote>
              </template>

              <p v-if="item.ai_meta" class="mt-12px mb-0 text-12px text-muted">
                AI 解析置信度 {{ Math.round(Number(item.ai_meta.confidence ?? 0) * 100) }}% · 来源
                {{ item.ai_meta.source }}
              </p>
            </section>

            <ItemLogPanel :item-id="item.id" :logs="item.logs" @changed="load" />
          </div>

          <aside class="flex flex-col gap-16px">
            <section class="card-pad">
              <h3 class="mt-0 mb-12px text-14px font-600 text-ink">属性</h3>
              <dl class="m-0 grid grid-cols-[76px_1fr] gap-x-12px gap-y-8px text-13px">
                <dt class="text-muted">项目</dt>
                <dd class="m-0 break-words">{{ item.project?.name ?? '未归类' }}</dd>
                <dt class="text-muted">负责人</dt>
                <dd class="m-0">{{ item.assignee?.display_name ?? '未指派' }}</dd>
                <dt class="text-muted">提出人</dt>
                <dd class="m-0">{{ item.reporter?.display_name ?? '-' }}</dd>
                <dt class="text-muted">截止日期</dt>
                <dd class="m-0 tabular-nums">{{ item.due_date ?? '-' }}</dd>
                <dt class="text-muted">完成时间</dt>
                <dd class="m-0 tabular-nums">{{ formatDateTime(item.completed_at) }}</dd>
                <dt class="text-muted">来源</dt>
                <dd class="m-0 break-words">{{ item.source ?? '-' }}</dd>
                <dt class="text-muted">外部编号</dt>
                <dd class="m-0 break-words">{{ item.external_ref ?? '-' }}</dd>
              </dl>
            </section>

            <ItemWorklogPanel :item-id="item.id" :estimated-days="item.estimated_days" @changed="load" />

            <ItemAttachmentPanel :item-id="item.id" :attachments="item.attachments" @changed="load" />
          </aside>
        </div>

        <ItemFormDialog v-if="canManageItem" v-model:visible="formVisible" :item="item" @saved="load" />
      </template>
    </div>
  </NSpin>
</template>

<style scoped></style>
