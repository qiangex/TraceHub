<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import type { FlatResponseData } from '@sa/axios';
import { deleteAiProvider, fetchAiProviders } from '@/service/api';
import {
  PERM_AI_PROVIDER_ADD,
  PERM_AI_PROVIDER_EDIT,
  PERM_AI_PROVIDER_REMOVE,
  PERM_AI_PROVIDER_TEST
} from '@/constants/permissions';
import { useAppStore } from '@/store/modules/app';
import { useAuth } from '@/hooks/business/use-auth';
import { useNaiveTable } from '@/hooks/common/table';
import SvgIcon from '@/components/common/svg-icon.vue';
import AiSettingsDialog from './components/ai-settings-dialog.vue';
import ProviderFormDialog from './components/provider-form-dialog.vue';
import { createProviderColumns } from './modules/provider-columns';

/**
 * AI 能力 → 模型配置。
 *
 * 全局只维护一个默认和一个备用模型；业务调用由后端按"默认 → 备用"降级。
 */
const { hasAuth } = useAuth();
const appStore = useAppStore();
const refreshing = ref(false);
const formVisible = ref(false);
const settingsVisible = ref(false);
const editing = ref<Api.Ai.Provider | null>(null);
const canAdd = computed(() => hasAuth(PERM_AI_PROVIDER_ADD));
const canEdit = computed(() => hasAuth(PERM_AI_PROVIDER_EDIT));
const canRemove = computed(() => hasAuth(PERM_AI_PROVIDER_REMOVE));
const canPullModels = computed(() => hasAuth(PERM_AI_PROVIDER_TEST));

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
      fixedActions: !appStore.isMobile,
      onEdit: openEdit,
      onRemove: remove
    })
});

const defaultProvider = computed(() => data.value.find(provider => provider.role === 'default') ?? null);
const fallbackProvider = computed(() => data.value.find(provider => provider.role === 'fallback') ?? null);
const activeCount = computed(() => data.value.filter(provider => provider.is_active).length);
const defaultHint = computed(() => providerHint(defaultProvider.value, '默认为'));
const fallbackHint = computed(() => providerHint(fallbackProvider.value, '备用为'));

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function providerHint(provider: Api.Ai.Provider | null, prefix: string) {
  if (!provider) return `${prefix} -`;

  return `${prefix} ${provider.current_model || '未选择模型'}${provider.is_active ? '' : ' · 服务已停用'}`;
}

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
            <span class="block truncate text-11px text-muted">{{ defaultHint }}</span>
          </div>
        </div>
        <div class="flex min-w-0 items-center gap-10px bg-panel px-16px py-14px max-sm:px-12px">
          <span class="grid h-34px w-34px shrink-0 place-items-center rd-10px bg-warn-soft text-18px text-warn">
            <SvgIcon icon="mdi:shield-sync-outline" />
          </span>
          <div class="min-w-0">
            <strong class="block truncate text-13px font-600 text-ink">{{ fallbackProvider?.name ?? '未设置' }}</strong>
            <span class="block truncate text-11px text-muted">{{ fallbackHint }}</span>
          </div>
        </div>
      </div>

      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <span class="text-12px text-muted">共 {{ data.length }} 个模型服务</span>
        <div class="ml-auto flex flex-wrap items-center gap-8px max-sm:w-full max-sm:justify-end">
          <NButton v-if="canEdit" size="small" @click="settingsVisible = true">
            <template #icon><SvgIcon icon="mdi:tune-variant" /></template>
            调用设置
          </NButton>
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
          >
            <template #empty>
              <div class="flex flex-col items-center gap-10px py-24px">
                <SvgIcon icon="mdi:head-cog-outline" class="text-28px text-muted" />
                <p class="m-0 text-13px text-muted">还没有模型配置</p>
                <p class="m-0 max-w-340px text-center text-11px leading-5 text-muted">
                  先新增模型服务并设置默认模型；备用模型用于调用失败时自动降级。
                </p>
                <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">新增配置</NButton>
              </div>
            </template>
          </NDataTable>
        </div>
      </div>
    </section>

    <ProviderFormDialog
      v-model:visible="formVisible"
      :provider="editing"
      :allow-pull-models="canPullModels"
      @saved="refresh"
    />
    <AiSettingsDialog v-model:visible="settingsVisible" />
  </div>
</template>
