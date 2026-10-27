<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { FlatResponseData } from '@sa/axios';
import {
  deleteAiProvider,
  fetchAiProviders,
  fetchAiProviderModels,
  setAiProviderDefault,
  setAiProviderFallback
} from '@/service/api';
import { useAuth } from '@/hooks/business/auth';
import { useNaiveTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createProviderColumns } from '../modules/table-columns';
import ProviderFormDialog from '../modules/provider-form-dialog.vue';
import ProviderTestDialog from '../modules/provider-test-dialog.vue';

/**
 * AI 能力 → 模型配置。
 *
 * 全局只维护一个默认和一个备用模型；业务调用由后端按"默认 → 备用 → 环境变量"降级。
 */
const { hasAuth } = useAuth();
const refreshing = ref(false);
const formVisible = ref(false);
const editing = ref<Api.Ai.Provider | null>(null);
const testVisible = ref(false);
const testProvider = ref<Api.Ai.Provider | null>(null);
const testMode = ref<'connection' | 'chat'>('connection');
const tableThemeOverrides = { borderColor: 'var(--th-line)' };

const canAdd = computed(() => hasAuth('ai:provider:add'));
const canEdit = computed(() => hasAuth('ai:provider:edit'));
const canRemove = computed(() => hasAuth('ai:provider:remove'));
const canTest = computed(() => hasAuth('ai:provider:test'));

const { columns, data, loading, getData } = useNaiveTable<
  FlatResponseData<unknown, Api.Ai.Provider[]>,
  Api.Ai.Provider
>({
  api: () => fetchAiProviders(),
  transform: response => response.data ?? [],
  immediate: false,
  columns: () =>
    createProviderColumns({
      rowNumberOf: index => index + 1,
      canEdit: canEdit.value,
      canRemove: canRemove.value,
      canTest: canTest.value,
      onEdit: openEdit,
      onRemove: remove,
      onSetDefault: setDefault,
      onSetFallback: setFallback,
      onPullModels: pullModels,
      onTestConnection: provider => openTest(provider, 'connection'),
      onTestChat: provider => openTest(provider, 'chat')
    })
});

const defaultProvider = computed(() => data.value.find(provider => provider.role === 'default') ?? null);
const fallbackProvider = computed(() => data.value.find(provider => provider.role === 'fallback') ?? null);
const activeCount = computed(() => data.value.filter(provider => provider.is_active).length);

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

async function refresh() {
  refreshing.value = true;
  try {
    await getData();
  } finally {
    refreshing.value = false;
  }
}

function openCreate() {
  editing.value = null;
  formVisible.value = true;
}

function openEdit(provider: Api.Ai.Provider) {
  editing.value = provider;
  formVisible.value = true;
}

function openTest(provider: Api.Ai.Provider, mode: 'connection' | 'chat') {
  testProvider.value = provider;
  testMode.value = mode;
  testVisible.value = true;
}

function setDefault(provider: Api.Ai.Provider) {
  confirmRoleChange(provider, 'default');
}

function setFallback(provider: Api.Ai.Provider) {
  confirmRoleChange(provider, 'fallback');
}

function confirmRoleChange(provider: Api.Ai.Provider, role: 'default' | 'fallback') {
  const label = role === 'default' ? '默认模型' : '备用模型';
  window.$dialog?.warning({
    title: `设为${label}`,
    content: `确认把「${provider.name}」设为${label}？同一角色只会保留这一个配置。`,
    positiveText: '确认设置',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } =
        role === 'default' ? await setAiProviderDefault(provider.id) : await setAiProviderFallback(provider.id);
      if (error) return;
      window.$message?.success(`已设为${label}`);
      await refresh();
    }
  });
}

function pullModels(provider: Api.Ai.Provider) {
  window.$dialog?.warning({
    title: '拉取模型列表',
    content: `确认从「${provider.name}」的 /models 接口同步模型列表？`,
    positiveText: '开始拉取',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { data: result, error } = await fetchAiProviderModels(provider.id);
      if (error) return;
      window.$message?.success(`已同步 ${result?.models.length ?? 0} 个模型`);
      await refresh();
    }
  });
}

function remove(provider: Api.Ai.Provider) {
  window.$dialog?.warning({
    title: '删除模型配置',
    content: `确认删除「${provider.name}」？已有调用记录会保留，但不再关联该配置。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteAiProvider(provider.id);
      if (error) return;
      window.$message?.success('已删除');
      await refresh();
    }
  });
}

onMounted(refresh);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <section class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="grid shrink-0 grid-cols-2 gap-px border-b border-line bg-line lg:grid-cols-4">
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-primary-soft text-18px text-primary">
            <SvgIcon icon="mdi:head-cog-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ink">{{ data.length }}</strong>
            <span class="block text-11px text-muted">配置总数</span>
          </div>
        </div>
        <div class="flex items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-ok-soft text-18px text-ok">
            <SvgIcon icon="mdi:check-decagram-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block text-20px font-650 tabular-nums text-ok">{{ activeCount }}</strong>
            <span class="block text-11px text-muted">启用中</span>
          </div>
        </div>
        <div class="flex min-w-0 items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-primary-soft text-18px text-primary">
            <SvgIcon icon="mdi:star-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block truncate text-13px font-600 text-ink">{{ defaultProvider?.name ?? '未设置' }}</strong>
            <span class="block truncate text-11px text-muted">默认为 {{ defaultProvider?.current_model || '-' }}</span>
          </div>
        </div>
        <div class="flex min-w-0 items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-warn-soft text-18px text-warn">
            <SvgIcon icon="mdi:shield-sync-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block truncate text-13px font-600 text-ink">{{ fallbackProvider?.name ?? '未设置' }}</strong>
            <span class="block truncate text-11px text-muted">备用为 {{ fallbackProvider?.current_model || '-' }}</span>
          </div>
        </div>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <span class="text-12px text-muted">共 {{ data.length }} 个模型服务</span>
        <div class="ml-auto flex flex-wrap items-center gap-8px max-sm:w-full max-sm:justify-end">
          <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            新增配置
          </NButton>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            size="small"
            flex-height
            class="h-full"
            :bordered="false"
            :single-line="false"
            :columns="columns"
            :data="data"
            :loading="loading || refreshing"
            :row-key="row => row.id"
            :scroll-x="scrollX"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <div class="flex flex-col items-center gap-10px py-24px">
                <SvgIcon icon="mdi:head-cog-outline" class="text-28px text-muted" />
                <p class="m-0 text-13px text-muted">还没有模型配置</p>
                <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">新增配置</NButton>
              </div>
            </template>
          </NDataTable>
        </div>
      </div>
    </section>

    <ProviderFormDialog v-model:visible="formVisible" :provider="editing" @saved="refresh" />
    <ProviderTestDialog
      v-model:visible="testVisible"
      :provider="testProvider"
      :mode="testMode"
      @completed="refresh"
    />
  </div>
</template>

<style scoped></style>
