<script setup lang="ts">
import { NButton, NInput, NSelect } from 'naive-ui'
import { RotateCcw } from 'lucide-vue-next'

import { LedgerView } from '@/enum'
import type { ItemStatus, ItemType } from '@/typings/api'

interface FilterState {
  q: string
  project_id: number | null
  type: ItemType[]
  status: ItemStatus[]
  assignee_id: number | null
  sort: string
}

defineProps<{
  quickViews: { key: LedgerView; label: string; hint: string }[]
  quickView: LedgerView
  filters: FilterState
  extraRangeLabels: string[]
  hasFilters: boolean
  projectOptions: { label: string; value: number }[]
  userOptions: { label: string; value: number }[]
  typeOptions: { label: string; value: string }[]
  statusOptions: { label: string; value: string }[]
}>()

const emit = defineEmits<{
  'switch-view': [view: LedgerView]
  reset: []
}>()
</script>

<template>
  <aside class="card-pad w-full shrink-0 lg:w-[212px]">
    <nav class="grid grid-cols-2 gap-1 lg:flex lg:flex-col">
      <button
        v-for="view in quickViews"
        :key="view.key"
        type="button"
        class="cursor-pointer rounded-lg px-3 py-2 text-left text-[13px] transition-colors"
        :class="
          quickView === view.key
            ? 'bg-accent-soft font-medium text-accent'
            : 'text-ink-soft hover:bg-sunken hover:text-ink'
        "
        @click="emit('switch-view', view.key)"
      >
        {{ view.label }}
        <span class="mt-0.5 block text-[11px] font-normal text-muted">{{ view.hint }}</span>
      </button>
    </nav>

    <div class="my-4 h-px bg-line" />

    <div class="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-1">
      <div>
        <label class="field-label">关键词</label>
        <NInput v-model:value="filters.q" style="width: 100%" placeholder="标题 / 描述 / 原文" clearable />
      </div>
      <div>
        <label class="field-label">项目</label>
        <NSelect
          v-model:value="filters.project_id"
          style="width: 100%"
          :options="projectOptions"
          placeholder="全部项目"
          clearable
        />
      </div>
      <div>
        <label class="field-label">类型</label>
        <NSelect
          v-model:value="filters.type"
          style="width: 100%"
          :options="typeOptions"
          placeholder="全部类型"
          multiple
          clearable
          :max-tag-count="2"
        />
      </div>
      <div>
        <label class="field-label">状态</label>
        <NSelect
          v-model:value="filters.status"
          style="width: 100%"
          :options="statusOptions"
          placeholder="全部状态"
          multiple
          clearable
          :max-tag-count="2"
        />
      </div>
      <div>
        <label class="field-label">负责人</label>
        <NSelect
          v-model:value="filters.assignee_id"
          style="width: 100%"
          :options="userOptions"
          placeholder="全部成员"
          clearable
        />
      </div>
    </div>

    <!-- 外部链接带进来的条件不在面板上，但必须让人看得见 -->
    <div v-if="extraRangeLabels.length" class="mt-4 border-t border-line pt-4">
      <p class="field-label">额外筛选条件</p>
      <p v-for="line in extraRangeLabels" :key="line" class="m-0 text-[11px] leading-relaxed text-muted tabular">
        {{ line }}
      </p>
    </div>

    <div v-if="hasFilters || quickView !== 'all'" class="mt-4 border-t border-line pt-4">
      <NButton block quaternary @click="emit('reset')">
        <template #icon><RotateCcw :size="14" /></template>
        重置筛选
      </NButton>
    </div>
  </aside>
</template>
