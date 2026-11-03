<script setup lang="ts">
import { computed } from 'vue';
import { useMetaStore } from '@/store/modules/meta';

defineOptions({
  name: 'DocumentOptions'
});

const props = withDefaults(
  defineProps<{
    phase?: 'parse' | 'commit';
    llmAvailable: boolean | null;
    optionsLoading?: boolean;
  }>(),
  {
    phase: 'parse',
    optionsLoading: false
  }
);

const metaStore = useMetaStore();

const mode = defineModel<Api.Document.Mode>('mode', { required: true });
const projectId = defineModel<number | null>('projectId', { required: true });
const assigneeId = defineModel<number | null>('assigneeId', { required: true });
const createWorklogs = defineModel<boolean>('createWorklogs', { required: true });

const modeOptions = computed(() => [
  {
    label: props.llmAvailable === false ? '自动（仅内置规则）' : '自动（规则线索 + 大模型）',
    value: 'auto' as const
  },
  { label: '只用内置规则', value: 'rule' as const },
  {
    label: props.llmAvailable === false ? '大模型（当前未配置）' : '直接用大模型',
    value: 'ai' as const,
    disabled: props.llmAvailable === false
  }
]);

const llmState = computed<{ label: string; type: 'default' | 'success' | 'warning' }>(() => {
  if (props.optionsLoading && props.llmAvailable === null) return { label: '检测中', type: 'default' };
  if (props.llmAvailable === false) return { label: '仅规则可用', type: 'warning' };
  if (props.llmAvailable === true) return { label: '大模型已就绪', type: 'success' };

  return { label: '能力未知', type: 'default' };
});

const llmHint = computed(() => {
  if (props.optionsLoading && props.llmAvailable === null) {
    return '正在读取服务端解析能力，内置规则始终可用。';
  }
  if (props.llmAvailable === false) {
    return '当前只启用内置规则。结构清晰的 Markdown、Word 和 Excel 解析最稳。';
  }
  if (props.llmAvailable === true) {
    return '规则提取日期、人天、来源和图片位置，大模型按语义拆条并合并线索，不按固定文档模板硬切。';
  }

  return '解析能力由服务端检测；未配置模型时仍可使用内置规则。';
});
</script>

<template>
  <aside v-if="phase === 'parse'" class="card-pad w-full shrink-0 lg:w-260px">
    <header class="mb-16px flex items-start gap-10px">
      <span class="grid h-30px w-30px shrink-0 place-items-center rd-8px bg-primary-soft text-16px text-primary">
        <SvgIcon icon="mdi:tune-variant" />
      </span>
      <div class="min-w-0">
        <div class="flex flex-wrap items-center gap-6px">
          <h2 class="m-0 text-13px font-600 text-ink">解析设置</h2>
          <NTag size="small" :bordered="false" :type="llmState.type">{{ llmState.label }}</NTag>
        </div>
        <p class="mt-3px mb-0 text-11px leading-relaxed text-muted">设置只影响本次导入，之后仍能在台账修改。</p>
      </div>
    </header>

    <label class="field-label">解析方式</label>
    <NSelect v-model:value="mode" class="w-full" :options="modeOptions" />
    <p class="mt-8px mb-0 text-11px leading-relaxed text-muted">{{ llmHint }}</p>

    <div class="my-16px h-1px bg-line" />

    <label class="field-label">默认归属项目</label>
    <NSelect
      v-model:value="projectId"
      class="w-full"
      :options="metaStore.projectOptions"
      placeholder="条目自带项目时以条目为准"
      filterable
      clearable
    />

    <div class="my-16px h-1px bg-line" />

    <label class="field-label">默认负责人</label>
    <NSelect
      v-model:value="assigneeId"
      class="w-full"
      :options="metaStore.userOptions"
      placeholder="不指定"
      filterable
      clearable
    />

    <div class="my-16px h-1px bg-line" />

    <div class="flex items-center justify-between gap-12px">
      <div>
        <p class="m-0 text-13px font-500 text-ink">按人天同时记工时</p>
        <p class="mt-4px mb-0 text-11px leading-relaxed text-muted">识别到「N天」时顺带生成报工。</p>
      </div>
      <NSwitch v-model:value="createWorklogs" size="small" />
    </div>
  </aside>

  <aside v-else class="card px-16px py-14px">
    <div class="flex flex-wrap items-end gap-x-16px gap-y-12px">
      <div class="min-w-180px flex-1">
        <div class="mb-6px flex items-center gap-7px">
          <SvgIcon icon="mdi:archive-arrow-down-outline" class="text-15px text-primary" />
          <span class="text-13px font-600 text-ink">本次入库设置</span>
        </div>
        <p class="m-0 text-11px leading-relaxed text-muted">条目自己带项目的优先；这里只做兜底。</p>
      </div>

      <div class="w-220px max-sm:w-full">
        <label class="field-label">默认项目</label>
        <NSelect
          v-model:value="projectId"
          :options="metaStore.projectOptions"
          placeholder="未归类"
          filterable
          clearable
        />
      </div>

      <div class="w-180px max-sm:w-full">
        <label class="field-label">默认负责人</label>
        <NSelect
          v-model:value="assigneeId"
          :options="metaStore.userOptions"
          placeholder="不指定"
          filterable
          clearable
        />
      </div>

      <label class="flex h-34px cursor-pointer items-center gap-8px text-12px text-ink">
        <NSwitch v-model:value="createWorklogs" size="small" />
        同时记工时
      </label>
    </div>
  </aside>
</template>

<style scoped></style>
