<script setup lang="ts">
import { NButton, NCheckbox, NSelect, NSpin } from 'naive-ui'
import { Plus } from 'lucide-vue-next'
import { onMounted, ref, watch } from 'vue'

import PageHeader from '@/components/common/page-header/index.vue'
import ItemCard from '@/components/custom/item-card/index.vue'
import ItemFormDialog from '@/components/custom/item-form-dialog/index.vue'
import { OPEN_STATUSES } from '@/constants'
import { useBoolean } from '@/hooks/common/use-boolean'
import { useLoading } from '@/hooks/common/use-loading'
import { changeItemStatus, fetchBoard } from '@/service/api'
import { useMetaStore } from '@/store/modules/meta'
import type { BoardColumn, Item, ItemFilters, ItemStatus } from '@/typings/api'
import { itemChangedBus } from '@/utils/event-bus'
import { message } from '@/utils/feedback'

/**
 * 项目看板：固定按状态分列，拖动卡片即流转状态。
 * 其他分组维度不做——那是"换个角度看同一批数据"，用记录台账的筛选就够了。
 */
defineOptions({ name: 'board' })

const metaStore = useMetaStore()
const { loading, withLoading } = useLoading()
const { bool: formVisible, setTrue: openForm } = useBoolean()

const columns = ref<BoardColumn[]>([])
const projectId = ref<number | null>(null)
const onlyOpen = ref(true)
const dragging = ref<Item | null>(null)
const dragOverColumn = ref<string | null>(null)

async function load() {
  await withLoading(async () => {
    const filters: ItemFilters & { group_by: string } = {
      group_by: 'status',
      project_id: projectId.value,
    }
    if (onlyOpen.value) filters.status = OPEN_STATUSES
    columns.value = await fetchBoard(filters)
  })
}

function onDragStart(item: Item) {
  dragging.value = item
}

function onDragEnd() {
  dragging.value = null
  dragOverColumn.value = null
}

/** 拖到某一列即视为流转到该状态。 */
async function onDrop(columnKey: string) {
  dragOverColumn.value = null
  const item = dragging.value
  dragging.value = null

  if (!item || item.status === columnKey) return

  try {
    await changeItemStatus(item.id, columnKey as ItemStatus)
    message()?.success(`${item.code} 已流转`)
  } finally {
    load()
  }
}

watch([projectId, onlyOpen], load)
onMounted(load)
itemChangedBus.on(load)
</script>

<template>
  <div class="flex h-full flex-col px-4 pt-5 pb-5 sm:px-6 lg:px-7 lg:pt-6">
    <PageHeader title="项目看板" subtitle="拖动卡片到其他列即可流转状态">
      <template #actions>
        <NButton type="primary" @click="openForm">
          <template #icon><Plus :size="15" /></template>
          新建记录
        </NButton>
      </template>
    </PageHeader>

    <div class="mb-4 flex flex-wrap items-center gap-3">
      <NSelect
        v-model:value="projectId"
        style="width: 180px"
        :options="metaStore.projectOptions"
        placeholder="全部项目"
        clearable
      />
      <NCheckbox v-model:checked="onlyOpen">只看未闭环</NCheckbox>
    </div>

    <!-- content-class 让 NSpin 的内容容器跟着撑满，看板列才能等高 -->
    <NSpin :show="loading" class="min-h-0 flex-1" content-class="h-full">
      <div class="flex h-full gap-4 overflow-x-auto pb-2">
        <section
          v-for="column in columns"
          :key="column.key"
          class="flex h-full w-[262px] shrink-0 flex-col border border-line bg-sunken transition-colors"
          :class="dragOverColumn === column.key && 'border-accent bg-accent-soft'"
          style="border-radius: var(--radius-card)"
          @dragover.prevent="dragOverColumn = column.key"
          @dragleave="dragOverColumn = dragOverColumn === column.key ? null : dragOverColumn"
          @drop.prevent="onDrop(column.key)"
        >
          <div class="flex items-center gap-2 px-4 pt-3.5 pb-2.5">
            <span class="text-[13px] font-semibold text-ink">{{ column.label }}</span>
            <span class="rounded-full bg-panel px-2 text-[11px] leading-[18px] text-muted tabular">
              {{ column.items.length }}
            </span>
          </div>

          <div class="flex flex-1 flex-col gap-2.5 overflow-y-auto px-3 pt-1 pb-3.5">
            <div
              v-for="item in column.items"
              :key="item.id"
              class="cursor-grab"
              draggable="true"
              @dragstart="onDragStart(item)"
              @dragend="onDragEnd"
            >
              <ItemCard :item="item" />
            </div>
            <p v-if="!column.items.length" class="m-0 py-4 text-center text-xs text-muted">空</p>
          </div>
        </section>
      </div>
    </NSpin>

    <ItemFormDialog v-model="formVisible" :default-project-id="projectId" @saved="load" />
  </div>
</template>
