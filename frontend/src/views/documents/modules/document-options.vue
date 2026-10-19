<script setup lang="ts">
import { useMetaStore } from '@/store/modules/meta';

defineOptions({
  name: 'DocumentOptions'
});

defineProps<{
  llmAvailable: boolean;
}>();

const metaStore = useMetaStore();

const mode = defineModel<Api.Document.Mode>('mode', { required: true });
const projectId = defineModel<number | null>('projectId', { required: true });
const assigneeId = defineModel<number | null>('assigneeId', { required: true });
const createWorklogs = defineModel<boolean>('createWorklogs', { required: true });

const modeOptions = [
  { label: '自动（先规则，切不动用大模型）', value: 'auto' as const },
  { label: '只用内置规则', value: 'rule' as const },
  { label: '直接用大模型', value: 'ai' as const }
];
</script>

<template>
  <aside class="card-pad w-full shrink-0 lg:w-260px">
    <label class="field-label">解析方式</label>
    <NSelect v-model:value="mode" class="w-full" :options="modeOptions" />
    <p class="mt-8px mb-0 text-11px leading-relaxed text-muted">
      需求文档不一定有固定格式。内置规则先上，切不动再交给大模型；
      <span class="font-600">{{ llmAvailable ? '当前已接入大模型。' : '当前未配置大模型，只有规则可用。' }}</span>
    </p>

    <div class="my-16px h-1px bg-line" />

    <label class="field-label">默认归属项目</label>
    <NSelect
      v-model:value="projectId"
      class="w-full"
      :options="metaStore.projectOptions"
      placeholder="条目自己带项目时以条目为准"
      clearable
    />

    <div class="my-16px h-1px bg-line" />

    <label class="field-label">默认负责人</label>
    <NSelect v-model:value="assigneeId" class="w-full" :options="metaStore.userOptions" placeholder="不指定" clearable />

    <div class="my-16px h-1px bg-line" />

    <label class="flex cursor-pointer items-center gap-8px text-13px text-ink">
      <NSwitch v-model:value="createWorklogs" size="small" />
      按人天同时记工时
    </label>
    <p class="mt-8px mb-0 text-11px leading-relaxed text-muted">
      文档里写了「N天」的条目会顺手记一笔报工，方便后面直接做工时上报。
    </p>
  </aside>
</template>

<style scoped></style>
