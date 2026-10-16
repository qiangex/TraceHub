<script setup lang="ts">
import { ref } from 'vue';

const props = defineProps<{
  count: number;
  pending: boolean;
  userOptions: { label: string; value: number }[];
  tagOptions: { label: string; value: number }[];
  statusOptions: { label: string; value: string }[];
}>();

const emit = defineEmits<{
  changeStatus: [status: Api.Item.Status];
  assignAssignee: [assigneeId: number];
  addTag: [tagId: number];
  clearAssignee: [];
  markDone: [];
  clear: [];
}>();

const assignee = ref<number | null>(null);
const tag = ref<number | null>(null);
const status = ref<Api.Item.Status | null>(null);

/** 改状态和指派都是"选完即执行"，执行后把控件清回占位状态。 */
function changeStatus(value: Api.Item.Status) {
  emit('changeStatus', value);
  status.value = null;
}

function assign(value: number) {
  emit('assignAssignee', value);
  assignee.value = null;
}

function addTag(value: number) {
  emit('addTag', value);
  tag.value = null;
}
</script>

<template>
  <div class="flex flex-wrap items-center gap-8px border-b border-line bg-primary-50 px-20px py-10px">
    <span class="text-13px font-500 text-primary">已选 {{ count }} 条</span>

    <NSelect
      :value="status"
      class="w-132px"
      size="small"
      :options="statusOptions"
      :disabled="pending"
      placeholder="改状态"
      @update:value="changeStatus"
    />
    <NSelect
      :value="assignee"
      class="w-148px"
      size="small"
      :options="userOptions"
      :disabled="pending"
      placeholder="改负责人"
      @update:value="assign"
    />
    <NSelect
      :value="tag"
      class="w-140px"
      size="small"
      :options="tagOptions"
      :disabled="pending"
      placeholder="加标签"
      @update:value="addTag"
    />
    <NButton size="small" :disabled="pending" @click="emit('clearAssignee')">
      <template #icon><SvgIcon icon="mdi:account-off-outline" /></template>
      清空负责人
    </NButton>
    <NPopconfirm @positive-click="emit('markDone')">
      <template #trigger>
        <NButton size="small" :disabled="pending" :loading="props.pending">标记完成</NButton>
      </template>
      把这 {{ count }} 条都标记为已完成？
    </NPopconfirm>

    <NButton size="small" quaternary class="ml-auto" @click="emit('clear')">
      <template #icon><SvgIcon icon="mdi:close" /></template>
      取消选择
    </NButton>
  </div>
</template>

<style scoped></style>
