<script setup lang="ts">
import { NButton, NSelect, NSpin } from 'naive-ui'
import { ArrowLeft, Trash2 } from 'lucide-vue-next'
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import MarkdownBlock from '@/components/common/markdown-block/index.vue'
import PriorityTag from '@/components/custom/priority-tag/index.vue'
import StatusTag from '@/components/custom/status-tag/index.vue'
import ItemFormDialog from '@/components/custom/item-form-dialog/index.vue'
import { ITEM_STATUSES, ITEM_TYPES, colorOf, labelOf } from '@/constants'
import { useBoolean } from '@/hooks/common/use-boolean'
import { useLoading } from '@/hooks/common/use-loading'
import { changeItemStatus, deleteItem, fetchItemDetail } from '@/service/api'
import type { ItemDetail, ItemStatus } from '@/typings/api'
import { formatDateTime } from '@/utils/common'
import { confirmDialog, message } from '@/utils/feedback'

import ItemAttachmentPanel from './modules/item-attachment-panel.vue'
import ItemLogPanel from './modules/item-log-panel.vue'

defineOptions({ name: 'item-detail' })

/**
 * 记录详情：一条记录的全部信息、跟进时间线和附件。
 *
 * 左栏是"这条记录本身"，右栏是属性与附件；状态流转放在页头，
 * 处理一条记录的路径是从上往下一条直线，不用来回找入口。
 */
const route = useRoute()
const router = useRouter()
const { loading, withLoading } = useLoading()
const { bool: formVisible, setTrue: openForm } = useBoolean()

const item = ref<ItemDetail | null>(null)

const itemId = computed(() => Number(route.params.id))
const statusOptions = ITEM_STATUSES.map((entry) => ({ label: entry.label, value: entry.value }))
const typeColor = computed(() => (item.value ? colorOf(ITEM_TYPES, item.value.type) : '#64748b'))

async function load() {
  await withLoading(async () => {
    item.value = await fetchItemDetail(itemId.value)
  })
}

async function changeStatus(value: string | number | null) {
  if (!item.value || !value || value === item.value.status) return
  item.value = await changeItemStatus(item.value.id, value as ItemStatus)
  message()?.success('状态已更新')
}

async function remove() {
  if (!item.value) return
  const ok = await confirmDialog({
    title: '删除记录',
    content: `确定删除 ${item.value.code}？可以稍后从回收站恢复。`,
    positiveText: '删除',
    danger: true,
  })
  if (!ok) return

  await deleteItem(item.value.id)
  message()?.success('已移入回收站')
  router.push({ name: 'ledger' })
}

watch(itemId, () => itemId.value && load())
onMounted(load)
</script>

<template>
  <NSpin :show="loading">
    <div class="page">
      <NButton quaternary size="small" class="mb-3" @click="router.back()">
        <template #icon><ArrowLeft :size="15" /></template>
        返回
      </NButton>

      <template v-if="item">
        <header class="mb-[18px] flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between lg:gap-5">
          <div class="min-w-0">
            <div class="mb-2 flex flex-wrap items-center gap-2">
              <span class="font-mono text-xs text-muted tabular">{{ item.code }}</span>
              <StatusTag :status="item.status" />
              <PriorityTag :priority="item.priority" />
              <span
                class="rounded px-2 text-xs leading-[19px]"
                :style="{ color: typeColor, background: `${typeColor}14` }"
              >
                {{ labelOf(ITEM_TYPES, item.type) }}
              </span>
              <span
                v-for="tag in item.tags"
                :key="tag.id"
                class="rounded border px-1.5 text-xs leading-[19px]"
                :style="{ color: tag.color, borderColor: `${tag.color}4d` }"
              >
                {{ tag.name }}
              </span>
            </div>
            <h2 class="m-0 text-[21px] leading-snug font-semibold text-ink">{{ item.title }}</h2>
            <p class="mt-1.5 mb-0 text-xs text-muted tabular">
              创建于 {{ formatDateTime(item.created_at) }}
              · 最后更新 {{ formatDateTime(item.last_activity_at) }}
            </p>
          </div>

          <div class="flex shrink-0 flex-wrap items-center gap-2">
            <NSelect
              :value="item.status"
              style="width: 120px"
              :options="statusOptions"
              @update:value="changeStatus"
            />
            <NButton @click="openForm">编辑</NButton>
            <NButton type="error" secondary @click="remove">
              <template #icon><Trash2 :size="14" /></template>
            </NButton>
          </div>
        </header>

        <div class="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <div class="flex flex-col gap-4">
            <section class="card-pad">
              <h3 class="mt-0 mb-3 text-sm font-semibold text-ink">描述</h3>
              <MarkdownBlock v-if="item.description" :source="item.description" />
              <p v-else class="m-0 text-sm text-muted">没有填写描述</p>

              <template v-if="item.raw_text">
                <h3 class="mt-5 mb-3 text-sm font-semibold text-ink">录入原文</h3>
                <blockquote
                  class="m-0 rounded-r-lg border-l-[3px] border-line bg-sunken px-3.5 py-2.5 text-[13px] leading-relaxed text-muted whitespace-pre-wrap"
                >
                  {{ item.raw_text }}
                </blockquote>
              </template>

              <p v-if="item.ai_meta" class="mt-3 mb-0 text-xs text-muted">
                AI 解析置信度 {{ Math.round(Number(item.ai_meta.confidence ?? 0) * 100) }}%
                · 来源 {{ item.ai_meta.source }}
              </p>
            </section>

            <ItemLogPanel :item-id="item.id" :logs="item.logs" @changed="load" />
          </div>

          <aside class="flex flex-col gap-4">
            <section class="card-pad">
              <h3 class="mt-0 mb-3 text-sm font-semibold text-ink">属性</h3>
              <dl class="m-0 grid grid-cols-[76px_1fr] gap-x-3 gap-y-2 text-[13px]">
                <dt class="text-muted">项目</dt>
                <dd class="m-0 break-words">{{ item.project?.name ?? '未归类' }}</dd>
                <dt class="text-muted">负责人</dt>
                <dd class="m-0">{{ item.assignee?.display_name ?? '未指派' }}</dd>
                <dt class="text-muted">提出人</dt>
                <dd class="m-0">{{ item.reporter?.display_name ?? '-' }}</dd>
                <dt class="text-muted">截止日期</dt>
                <dd class="m-0 tabular">{{ item.due_date ?? '-' }}</dd>
                <dt class="text-muted">完成时间</dt>
                <dd class="m-0 tabular">{{ formatDateTime(item.completed_at) }}</dd>
                <dt class="text-muted">来源</dt>
                <dd class="m-0 break-words">{{ item.source ?? '-' }}</dd>
                <dt class="text-muted">外部编号</dt>
                <dd class="m-0 break-words">{{ item.external_ref ?? '-' }}</dd>
              </dl>
            </section>

            <ItemAttachmentPanel :item-id="item.id" :attachments="item.attachments" @changed="load" />
          </aside>
        </div>

        <ItemFormDialog v-model="formVisible" :item="item" @saved="load" />
      </template>
    </div>
  </NSpin>
</template>
