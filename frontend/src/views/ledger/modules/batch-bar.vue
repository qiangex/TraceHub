<script setup lang="ts">
import { NButton, NPopconfirm, NSelect } from 'naive-ui'
import { UserRound, X } from 'lucide-vue-next'
import { ref } from 'vue'

import type { ItemStatus } from '@/typings/api'

const props = defineProps<{
  count: number
  pending: boolean
  userOptions: { label: string; value: number }[]
  tagOptions: { label: string; value: number }[]
  statusOptions: { label: string; value: string }[]
}>()

const emit = defineEmits<{
  'change-status': [status: ItemStatus]
  'assign-assignee': [assigneeId: number]
  'add-tag': [tagId: number]
  'clear-assignee': []
  'mark-done': []
  clear: []
}>()

const assignee = ref<number | null>(null)
const tag = ref<number | null>(null)
const status = ref<ItemStatus | null>(null)

/** 改状态和指派都是"选完即执行"，执行后把控件清回占位状态。 */
function changeStatus(value: ItemStatus) {
  emit('change-status', value)
  status.value = null
}

function assign(value: number) {
  emit('assign-assignee', value)
  assignee.value = null
}

function addTag(value: number) {
  emit('add-tag', value)
  tag.value = null
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-2 border-b border-line bg-accent-soft px-5 py-2.5">
    <span class="text-[13px] font-medium text-accent">已选 {{ count }} 条</span>

    <NSelect
      :value="status"
      style="width: 132px"
      size="small"
      :options="statusOptions"
      :disabled="pending"
      placeholder="改状态"
      @update:value="changeStatus"
    />
    <NSelect
      :value="assignee"
      style="width: 148px"
      size="small"
      :options="userOptions"
      :disabled="pending"
      placeholder="改负责人"
      @update:value="assign"
    />
    <NSelect
      :value="tag"
      style="width: 140px"
      size="small"
      :options="tagOptions"
      :disabled="pending"
      placeholder="加标签"
      @update:value="addTag"
    />
    <NButton size="small" :disabled="pending" @click="emit('clear-assignee')">
      <template #icon><UserRound :size="14" /></template>
      清空负责人
    </NButton>
    <NPopconfirm @positive-click="emit('mark-done')">
      <template #trigger>
        <NButton size="small" :disabled="pending" :loading="props.pending">标记完成</NButton>
      </template>
      把这 {{ count }} 条都标记为已完成？
    </NPopconfirm>

    <NButton size="small" quaternary class="ml-auto" @click="emit('clear')">
      <template #icon><X :size="14" /></template>
      取消选择
    </NButton>
  </div>
</template>
