<script setup lang="ts">
defineOptions({
  name: 'WorklogFilterBar'
});

defineProps<{
  monthOptions: Array<{ label: string; value: string }>;
  projectOptions: Array<{ label: string; value: number }>;
  userOptions: Array<{ label: string; value: number }>;
  isAdmin: boolean;
  canReset: boolean;
  canExport: boolean;
  canWrite: boolean;
}>();

const emit = defineEmits<{
  reset: [];
  export: [];
  create: [];
}>();

const month = defineModel<string>('month', { required: true });
const projectId = defineModel<number | null>('projectId', { required: true });
const userId = defineModel<number | null>('userId', { required: true });
</script>

<template>
  <div class="flex shrink-0 flex-wrap items-center gap-8px px-16px pt-14px max-sm:px-12px">
    <div class="flex min-w-0 flex-1 flex-wrap items-center gap-8px">
      <NSelect
        v-model:value="month"
        class="w-168px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="monthOptions"
        aria-label="月份"
      />
      <NSelect
        v-model:value="projectId"
        class="w-190px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="projectOptions"
        placeholder="全部项目"
        clearable
        filterable
        aria-label="项目"
      />
      <NSelect
        v-if="isAdmin"
        v-model:value="userId"
        class="w-160px max-sm:w-[calc(50%-4px)]"
        size="small"
        :options="userOptions"
        placeholder="全部成员"
        clearable
        filterable
        aria-label="成员"
      />
      <NButton size="small" quaternary :disabled="!canReset" @click="emit('reset')">
        <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
        重置
      </NButton>
    </div>

    <div class="ml-auto flex items-center gap-8px max-sm:ml-0 max-sm:w-full max-sm:justify-end">
      <NButton size="small" :disabled="!canExport" @click="emit('export')">
        <template #icon><SvgIcon icon="mdi:download-outline" /></template>
        导出 CSV
      </NButton>
      <NButton v-if="canWrite" size="small" type="primary" @click="emit('create')">
        <template #icon><SvgIcon icon="mdi:plus" /></template>
        记一笔工时
      </NButton>
    </div>
  </div>
</template>

<style scoped></style>
