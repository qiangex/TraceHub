<script setup lang="ts">
import type { LedgerFilterState } from '@/hooks/business/ledger';
import type { LedgerView } from '@/enum';

const props = defineProps<{
  quickViews: { key: LedgerView; label: string; hint: string }[];
  quickView: LedgerView;
  filters: LedgerFilterState;
  extraRangeLabels: string[];
  hasFilters: boolean;
  projectOptions: { label: string; value: number }[];
  userOptions: { label: string; value: number }[];
  typeOptions: { label: string; value: string }[];
  statusOptions: { label: string; value: string }[];
}>();

/**
 * props 只读，条件变更一律抛给页面去改。
 *
 * 面板上有 5 个字段，逐个 v-model 会带出 5 个 props 和 5 组 emit，
 * 所以统一成一个 patch 事件：一次性说清"哪几个字段变成了什么"。
 */
const emit = defineEmits<{
  switchView: [view: LedgerView];
  patch: [patch: Partial<LedgerFilterState>];
  reset: [];
}>();
</script>

<template>
  <aside class="card-pad w-full shrink-0 lg:w-212px">
    <nav class="grid grid-cols-2 gap-4px lg:flex lg:flex-col">
      <button
        v-for="view in quickViews"
        :key="view.key"
        type="button"
        class="cursor-pointer rd-8px px-12px py-8px text-left text-13px transition-colors"
        :class="
          quickView === view.key
            ? 'bg-primary-50 font-500 text-primary'
            : 'text-ink-soft hover:bg-sunken hover:text-ink'
        "
        @click="emit('switchView', view.key)"
      >
        {{ view.label }}
        <span class="mt-2px block text-11px font-normal text-muted">{{ view.hint }}</span>
      </button>
    </nav>

    <div class="my-16px h-1px bg-line" />

    <div class="grid gap-14px sm:grid-cols-2 lg:grid-cols-1">
      <div>
        <label class="field-label">关键词</label>
        <NInput
          :value="props.filters.q"
          class="w-full"
          placeholder="标题 / 描述 / 原文"
          clearable
          @update:value="value => emit('patch', { q: value })"
        />
      </div>
      <div>
        <label class="field-label">项目</label>
        <NSelect
          :value="props.filters.project_id"
          class="w-full"
          :options="projectOptions"
          placeholder="全部项目"
          clearable
          @update:value="value => emit('patch', { project_id: value })"
        />
      </div>
      <div>
        <label class="field-label">类型</label>
        <NSelect
          :value="props.filters.type"
          class="w-full"
          :options="typeOptions"
          placeholder="全部类型"
          multiple
          clearable
          :max-tag-count="2"
          @update:value="value => emit('patch', { type: value })"
        />
      </div>
      <div>
        <label class="field-label">状态</label>
        <NSelect
          :value="props.filters.status"
          class="w-full"
          :options="statusOptions"
          placeholder="全部状态"
          multiple
          clearable
          :max-tag-count="2"
          @update:value="value => emit('patch', { status: value })"
        />
      </div>
      <div>
        <label class="field-label">负责人</label>
        <NSelect
          :value="props.filters.assignee_id"
          class="w-full"
          :options="userOptions"
          placeholder="全部成员"
          clearable
          @update:value="value => emit('patch', { assignee_id: value })"
        />
      </div>
    </div>

    <!-- 外部链接带进来的条件不在面板上，但必须让人看得见 -->
    <div v-if="extraRangeLabels.length" class="mt-16px border-t border-line pt-16px">
      <p class="field-label">额外筛选条件</p>
      <p v-for="line in extraRangeLabels" :key="line" class="m-0 text-11px leading-relaxed tabular-nums text-muted">
        {{ line }}
      </p>
    </div>

    <div v-if="hasFilters || quickView !== 'all'" class="mt-16px border-t border-line pt-16px">
      <NButton block quaternary @click="emit('reset')">
        <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
        重置筛选
      </NButton>
    </div>
  </aside>
</template>

<style scoped></style>
