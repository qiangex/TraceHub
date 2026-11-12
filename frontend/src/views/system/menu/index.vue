<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue';
import { watchDebounced } from '@vueuse/core';
import { deleteMenu, fetchMenuRoutes, fetchMenuTree, updateMenu } from '@/service/api';
import {
  PERM_SYSTEM_MENU_ADD,
  PERM_SYSTEM_MENU_EDIT,
  PERM_SYSTEM_MENU_REMOVE
} from '@/constants/permissions';
import { useAuth } from '@/hooks/business/use-auth';
import { useNaiveTable } from '@/hooks/common/table';
import SvgIcon from '@/components/common/svg-icon.vue';
import MenuCascadeDeleteDialog from './components/menu-cascade-delete-dialog.vue';
import MenuFormDialog from './components/menu-form-dialog.vue';
import { createMenuColumns } from './modules/table-columns';

const keyword = ref('');
const statusFilter = ref<'all' | '0' | '1'>('all');
const refreshing = ref(false);
const formMenuTree = ref<Api.Menu.Node[]>([]);
const routes = ref<Record<string, { path: string; component: string }>>({});
const formVisible = ref(false);
const cascadeVisible = ref(false);
const editing = ref<Api.Menu.Node | null>(null);
const defaultParentId = ref<number | null>(null);
const defaultMenuType = ref<Api.Menu.MenuType>('M');
const defaultOrderNum = ref(1);
const expandedRowKeys = ref<Array<string | number>>([]);
const isExpandAll = ref(false);
const hasLoaded = ref(false);
const { hasAuth } = useAuth();

const canAdd = computed(() => hasAuth(PERM_SYSTEM_MENU_ADD));
const canEdit = computed(() => hasAuth(PERM_SYSTEM_MENU_EDIT));
const canRemove = computed(() => hasAuth(PERM_SYSTEM_MENU_REMOVE));

const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];

const { columns, data, loading, getData } = useNaiveTable<Awaited<ReturnType<typeof fetchMenuTree>>, Api.Menu.Node>({
  api: () =>
    fetchMenuTree({
      keyword: keyword.value || undefined,
      status: statusFilter.value === 'all' ? undefined : statusFilter.value
    }),
  transform: response => response.data ?? [],
  immediate: false,
  columns: () =>
    createMenuColumns({
      canAdd: canAdd.value,
      canEdit: canEdit.value,
      canRemove: canRemove.value,
      onAddChild: openAddChild,
      onEdit: openEdit,
      onRemove: remove,
      onToggleStatus: toggleStatus
    })
});

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

const hasFilters = computed(() => Boolean(keyword.value.trim()) || statusFilter.value !== 'all');
const canReset = computed(() => hasFilters.value);

function collectExpandedKeys(nodes: Api.Menu.Node[]): number[] {
  return nodes.flatMap(node => [...(node.children.length ? [node.id] : []), ...collectExpandedKeys(node.children)]);
}

function nextOrder(nodes: Api.Menu.Node[]): number {
  return Math.max(0, ...nodes.map(node => node.order_num)) + 1;
}

/** 默认折叠；搜索时展开命中层级，普通刷新时保留用户手动展开的节点。 */
watch(data, rows => {
  const expandableKeys = new Set(collectExpandedKeys(rows));
  if (isExpandAll.value || hasFilters.value) {
    expandedRowKeys.value = collectExpandedKeys(rows);
  } else if (!hasLoaded.value) {
    expandedRowKeys.value = [];
    hasLoaded.value = true;
  } else {
    expandedRowKeys.value = expandedRowKeys.value.filter(key => expandableKeys.has(Number(key)));
  }
});

watch(hasFilters, (active, previous) => {
  if (previous && !active && !isExpandAll.value) {
    expandedRowKeys.value = [];
  }
});

/** 筛选条件变化后自动查询，连续输入时只发一次请求。 */
watchDebounced([keyword, statusFilter], () => void getData(), {
  debounce: 300,
  maxWait: 1000
});

const renderExpandIcon = ({ expanded }: { expanded: boolean }) =>
  h(
    'span',
    {
      class: ['inline-flex items-center transition-transform duration-150', expanded ? 'rotate-90' : ''],
      'aria-hidden': true
    },
    [h(SvgIcon, { icon: 'mdi:chevron-right', class: 'text-14px text-muted' })]
  );

async function loadReferences() {
  const [{ data: menuTreeData }, { data: routeData }] = await Promise.all([fetchMenuTree(), fetchMenuRoutes()]);
  formMenuTree.value = menuTreeData ?? [];
  routes.value = routeData ?? {};
}

async function refreshAll() {
  refreshing.value = true;
  try {
    await Promise.all([loadReferences(), getData()]);
  } finally {
    refreshing.value = false;
  }
}

function rowKey(row: Api.Menu.Node) {
  return row.id;
}

function openCreate() {
  editing.value = null;
  defaultParentId.value = null;
  defaultMenuType.value = 'M';
  defaultOrderNum.value = nextOrder(data.value);
  formVisible.value = true;
}

function openAddChild(row: Api.Menu.Node) {
  editing.value = null;
  defaultParentId.value = row.id;
  defaultMenuType.value = row.menu_type === 'C' ? 'F' : 'C';
  defaultOrderNum.value = nextOrder(row.children);
  formVisible.value = true;
}

function openEdit(row: Api.Menu.Node) {
  editing.value = row;
  defaultParentId.value = row.parent_id;
  formVisible.value = true;
}

function remove(row: Api.Menu.Node) {
  window.$dialog?.warning({
    title: '删除菜单',
    content: `确认删除菜单「${row.menu_name}」？存在子菜单时不能直接删除。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteMenu(row.id);
      if (error) return;

      window.$message?.success('已删除');
      await refreshAll();
    }
  });
}

function toggleStatus(row: Api.Menu.Node) {
  const nextActive = row.status === '1';
  window.$dialog?.warning({
    title: nextActive ? '启用菜单' : '停用菜单',
    content: nextActive
      ? `确认启用菜单「${row.menu_name}」？启用后对应权限将重新生效。`
      : `确认停用菜单「${row.menu_name}」？停用后对应权限将不再生效，子菜单状态不受影响。`,
    positiveText: nextActive ? '确认启用' : '确认停用',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await updateMenu(row.id, { status: nextActive ? '0' : '1' });
      if (error) return;

      window.$message?.success(nextActive ? '已启用' : '已停用');
      await refreshAll();
    }
  });
}

function toggleExpandAll() {
  isExpandAll.value = !isExpandAll.value;
  expandedRowKeys.value = isExpandAll.value ? collectExpandedKeys(data.value) : [];
}

function handleExpandedKeysChange(keys: Array<string | number>) {
  expandedRowKeys.value = keys;
  const expandableKeys = collectExpandedKeys(data.value).map(String);
  isExpandAll.value = expandableKeys.length > 0 && expandableKeys.every(key => keys.map(String).includes(key));
}

function handleReset() {
  keyword.value = '';
  statusFilter.value = 'all';
}

onMounted(refreshAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col gap-12px">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="shrink-0 px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-center gap-x-16px gap-y-10px">
          <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
            <NInput
              v-model:value="keyword"
              class="w-260px max-sm:min-w-0 max-sm:flex-1"
              size="small"
              clearable
              placeholder="请输入菜单名称"
              aria-label="菜单名称"
            />
          </div>
          <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
            <NSelect
              v-model:value="statusFilter"
              class="w-140px max-sm:min-w-0 max-sm:flex-1"
              size="small"
              :options="statusOptions"
              aria-label="状态"
            />
          </div>
          <NButton class="max-sm:w-full" size="small" secondary :disabled="!canReset" @click="handleReset">
            <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
            重置筛选
          </NButton>
          <div class="ml-auto flex flex-wrap items-center gap-6px">
            <NButton v-if="canAdd" type="primary" size="small" @click="openCreate">
              <template #icon><SvgIcon icon="mdi:plus" /></template>
              新增
            </NButton>
            <NButton v-if="canRemove" type="error" secondary size="small" @click="cascadeVisible = true">
              <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
              级联删除
            </NButton>
            <NButton quaternary size="small" @click="toggleExpandAll">
              <template #icon>
                <SvgIcon :icon="isExpandAll ? 'mdi:unfold-less-horizontal' : 'mdi:unfold-more-horizontal'" />
              </template>
              展开/折叠
            </NButton>
          </div>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            v-model:expanded-row-keys="expandedRowKeys"
            flex-height
            size="small"
            class="h-full"
            :bordered="false"
            :single-line="false"
            :columns="columns"
            :data="data"
            :loading="loading || refreshing"
            :indent="20"
            :row-key="rowKey"
            :scroll-x="scrollX"
            :pagination="false"
            :render-expand-icon="renderExpandIcon"
            @update:expanded-row-keys="handleExpandedKeysChange"
          >
            <template #empty>
              <div class="flex flex-col items-center gap-10px py-24px">
                <SvgIcon
                  :icon="hasFilters ? 'mdi:filter-variant' : 'mdi:file-tree-outline'"
                  class="text-28px text-muted"
                />
                <p class="m-0 text-13px text-muted">
                  {{ hasFilters ? '没有匹配当前筛选条件的菜单' : '还没有可维护的菜单' }}
                </p>
                <NButton v-if="hasFilters" size="small" secondary @click="handleReset">清除筛选</NButton>
                <NButton v-else-if="canAdd" size="small" type="primary" @click="openCreate">新增菜单</NButton>
              </div>
            </template>
          </NDataTable>
        </div>
      </div>
    </div>

    <MenuFormDialog
      v-model:visible="formVisible"
      :menu="editing"
      :default-parent-id="defaultParentId"
      :default-menu-type="defaultMenuType"
      :default-order-num="defaultOrderNum"
      :menu-tree="formMenuTree"
      :routes="routes"
      @saved="refreshAll"
    />
    <MenuCascadeDeleteDialog v-model:visible="cascadeVisible" :menu-tree="formMenuTree" @deleted="refreshAll" />
  </div>
</template>
