<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { purgeOpsUnits } from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { useMetaStore } from '@/store/modules/meta';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_PURGE_RECORD_VIEW,
  PERM_OPS_UNIT_ADD,
  PERM_OPS_UNIT_PURGE,
  PERM_OPS_UNIT_REMOVE,
  PERM_OPS_UNIT_RESTORE
} from '@/constants/permissions';
import { OPS_UNIT_VIEWS } from '@/constants/ops';
import type { OpsUnitView } from '@/constants/ops';
import OpsDeleteRequestDialog from '@/components/custom/ops-delete-request-dialog.vue';
import OpsUnitFormDialog from '@/components/custom/ops-unit-form-dialog.vue';
import OpsUnitsFilterBar from './components/ops-units-filter-bar.vue';
import OpsUnitsPurgeTable from './components/ops-units-purge-table.vue';
import OpsUnitsRequestTable from './components/ops-units-request-table.vue';
import OpsUnitsUnitTable from './components/ops-units-unit-table.vue';

/**
 * 运维档案列表：一张卡片里切换全部、待审批、回收站和删除凭证。
 * 写操作都先确认，卡片行只在标题和详情按钮上进入详情。
 */
const { hasAuth, hasMenuAccess } = useAuth();
const metaStore = useMetaStore();
const route = useRoute();
const router = useRouter();

function parseView(value: unknown): OpsUnitView {
  const raw = Array.isArray(value) ? value[0] : value;
  return OPS_UNIT_VIEWS.some(item => item.value === raw) ? (raw as OpsUnitView) : 'all';
}

const view = ref<OpsUnitView>(parseView(route.query.view));
const filters = reactive<Api.Ops.UnitFilters>({
  keyword: '',
  locked: null,
  sort: '-updated_at'
});
const total = ref(0);
const formVisible = ref(false);
const editingUnit = ref<Api.Ops.UnitDetail | null>(null);
const requestVisible = ref(false);
const requestingUnit = ref<Api.Ops.UnitBrief | null>(null);
const unitTableRef = ref<{
  refresh: () => Promise<void>;
  batchRemove: () => void;
  batchRestore: () => void;
  batchPurge: () => void;
} | null>(null);
const requestTableRef = ref<{ refresh: () => Promise<void> } | null>(null);
const selectedCount = ref(0);

let queryTimer: ReturnType<typeof setTimeout> | null = null;

const currentView = computed(() => OPS_UNIT_VIEWS.find(item => item.value === view.value) ?? OPS_UNIT_VIEWS[0]);
const showFilters = computed(() => view.value === 'all' || view.value === 'trash');
const hasFilters = computed(
  () => Boolean(filters.keyword?.trim()) || filters.locked != null
);
const canAddUnit = computed(() => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_ADD));
const canRemoveUnit = computed(() => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_REMOVE));
const canRestoreUnit = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_RESTORE)
);
const canPurgeUnit = computed(() => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_PURGE));
const canViewPurgeRecords = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_PURGE_RECORD_VIEW)
);
const viewOptions = computed(() =>
  OPS_UNIT_VIEWS.filter(item => item.value !== 'purge' || canViewPurgeRecords.value)
);

const queryKey = computed(() =>
  JSON.stringify({
    view: view.value,
    keyword: filters.keyword,
    locked: filters.locked,
    sort: filters.sort
  })
);

const routeView = computed(() => parseView(route.query.view));

watch(queryKey, () => {
  if (!showFilters.value) return;
  if (queryTimer) clearTimeout(queryTimer);
  queryTimer = setTimeout(() => {
    void unitTableRef.value?.refresh();
  }, 280);
});

watch(routeView, nextView => {
  if (nextView === view.value) return;
  view.value = nextView;
  total.value = 0;
  selectedCount.value = 0;
});

function switchView(nextView: OpsUnitView) {
  view.value = nextView;
  total.value = 0;
  selectedCount.value = 0;

  if (routeView.value === nextView) return;

  const query = { ...route.query };
  if (nextView === 'all') delete query.view;
  else query.view = nextView;
  void router.replace({ query });
}

function patchFilters(patch: Partial<Api.Ops.UnitFilters>) {
  Object.assign(filters, patch);
}

function resetFilters() {
  Object.assign(filters, {
    keyword: '',
    locked: null,
    sort: '-updated_at'
  });
}

function openCreate() {
  editingUnit.value = null;
  formVisible.value = true;
}

function openDeleteRequest(unit: Api.Ops.UnitBrief) {
  requestingUnit.value = unit;
  requestVisible.value = true;
}

async function refreshCurrent() {
  if (view.value === 'all' || view.value === 'trash') {
    await unitTableRef.value?.refresh();
    return;
  }
  if (view.value === 'pending') {
    await requestTableRef.value?.refresh();
  }
}

function purgeAll() {
  window.$dialog?.error({
    title: '清空运维档案回收站',
    content: '此操作不可恢复。确认彻底删除当前数据范围内回收站的全部单位，并生成删除凭证？',
    positiveText: '确认彻底删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { data, error } = await purgeOpsUnits({ ids: [], purge_all: true });
      if (error || !data) return;
      window.$message?.success(`已彻底删除 ${data.purged} 个单位并生成删除凭证`);
      await refreshCurrent();
    }
  });
}

onMounted(() => {
  metaStore.load();
});

onBeforeUnmount(() => {
  if (queryTimer) clearTimeout(queryTimer);
});
</script>

<template>
  <div class="ops-page flex min-h-0 flex-1 flex-col">
    <div class="card flex min-h-0 flex-1 flex-col overflow-hidden shadow-sm">
      <div class="ops-view-bar">
        <NRadioGroup :value="view" size="small" @update:value="switchView">
          <NRadioButton v-for="item in viewOptions" :key="item.value" :value="item.value">
            {{ item.label }}
          </NRadioButton>
        </NRadioGroup>
        <span class="text-11.5px text-muted">{{ currentView.hint }}</span>
        <NTag class="ml-auto tabular-nums" size="tiny" round :bordered="false">{{ total }} 条</NTag>
      </div>

      <OpsUnitsFilterBar
        v-if="showFilters"
        :filters="filters"
        :can-reset="hasFilters"
        @patch="patchFilters"
        @reset="resetFilters"
      >
        <template #actions>
          <NButton v-if="view === 'all' && canAddUnit" size="small" type="primary" @click="openCreate">
            <template #icon><SvgIcon icon="mdi:plus" /></template>
            新建单位
          </NButton>
          <NButton
            v-if="view === 'all' && canRemoveUnit"
            size="small"
            type="error"
            secondary
            :disabled="!selectedCount"
            @click="unitTableRef?.batchRemove()"
          >
            <template #icon><SvgIcon icon="mdi:delete-outline" /></template>
            删除
          </NButton>
          <NButton
            v-if="view === 'trash' && canPurgeUnit"
            size="small"
            type="error"
            secondary
            @click="purgeAll"
          >
            <template #icon><SvgIcon icon="mdi:delete-forever-outline" /></template>
            清空回收站
          </NButton>
          <NButton
            v-if="view === 'trash' && canRestoreUnit"
            size="small"
            type="primary"
            secondary
            :disabled="!selectedCount"
            @click="unitTableRef?.batchRestore()"
          >
            <template #icon><SvgIcon icon="mdi:restore" /></template>
            恢复
          </NButton>
          <NButton
            v-if="view === 'trash' && canPurgeUnit"
            size="small"
            type="error"
            secondary
            :disabled="!selectedCount"
            @click="unitTableRef?.batchPurge()"
          >
            <template #icon><SvgIcon icon="mdi:delete-forever-outline" /></template>
            彻底删除
          </NButton>
        </template>
      </OpsUnitsFilterBar>

      <div class="flex min-h-0 flex-1 flex-col overflow-hidden px-16px pb-16px pt-14px">
        <OpsUnitsUnitTable
          v-if="view === 'all' || view === 'trash'"
          ref="unitTableRef"
          :view="view"
          :filters="filters"
          @request-delete="openDeleteRequest"
          @total-change="total = $event"
          @selection-change="selectedCount = $event"
          @sort-change="sort => patchFilters({ sort })"
        />
        <OpsUnitsRequestTable
          v-else-if="view === 'pending'"
          ref="requestTableRef"
          @total-change="total = $event"
        />
        <OpsUnitsPurgeTable v-else @total-change="total = $event" />
      </div>
    </div>

    <OpsUnitFormDialog v-model:visible="formVisible" :unit="editingUnit" @saved="refreshCurrent" />
    <OpsDeleteRequestDialog
      v-model:visible="requestVisible"
      :unit="requestingUnit"
      @submitted="refreshCurrent"
    />
  </div>
</template>

<style src="@/styles/pages/ops/units.css"></style>
