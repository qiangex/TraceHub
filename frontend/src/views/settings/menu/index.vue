<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { deleteMenu, fetchMenuRoutes, fetchMenuTree } from '@/service/api';
import { useNaiveTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createMenuColumns } from './modules/table-columns';
import MenuFormDialog from './modules/menu-form-dialog.vue';

const keyword = ref('');
const statusFilter = ref<'all' | '0' | '1'>('all');
const typeFilter = ref<'all' | Api.Menu.MenuType>('all');
const refreshing = ref(false);
const formMenuTree = ref<Api.Menu.Node[]>([]);
const routes = ref<Record<string, { path: string; component: string }>>({});
const formVisible = ref(false);
const editing = ref<Api.Menu.Node | null>(null);
const defaultParentId = ref<number | null>(null);
const expandedRowKeys = ref<Array<string | number>>([]);

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];
const typeOptions = [
  { label: '全部类型', value: 'all' },
  { label: '目录', value: 'M' },
  { label: '页面', value: 'C' },
  { label: '按钮', value: 'F' }
];

const { columns, data, loading, columnChecks, getData } = useNaiveTable<
  Awaited<ReturnType<typeof fetchMenuTree>>,
  Api.Menu.Node
>({
  api: () =>
    fetchMenuTree({
      keyword: keyword.value || undefined,
      status: statusFilter.value === 'all' ? undefined : statusFilter.value,
      menu_type: typeFilter.value === 'all' ? undefined : typeFilter.value
    }),
  transform: response => response.data ?? [],
  immediate: false,
  columns: () =>
    createMenuColumns({
      onAddChild: openAddChild,
      onEdit: openEdit,
      onRemove: remove
    })
});

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function collectExpandedKeys(nodes: Api.Menu.Node[]): number[] {
  return nodes.flatMap(node => [
    ...(node.children.length ? [node.id] : []),
    ...collectExpandedKeys(node.children)
  ]);
}

watch(data, rows => {
  expandedRowKeys.value = collectExpandedKeys(rows);
});

async function loadReferences() {
  const [{ data: menuTreeData }, { data: routeData }] = await Promise.all([
    fetchMenuTree(),
    fetchMenuRoutes()
  ]);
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
  formVisible.value = true;
}

function openAddChild(row: Api.Menu.Node) {
  editing.value = null;
  defaultParentId.value = row.id;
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
    content: `确认删除菜单「${row.menu_name}」？存在子菜单时不能删除，内置菜单不可删除。`,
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

watch([keyword, statusFilter, typeFilter], async () => {
  await getData();
});

onMounted(refreshAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <PageHeader>
      <template #left>
        <span class="text-12px text-muted">维护静态路由的显示、权限码与按钮入口</span>
      </template>
      <template #actions>
        <NButton type="primary" size="small" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:menu-open" /></template>
          新建菜单
        </NButton>
      </template>
    </PageHeader>

    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NInput v-model:value="keyword" class="w-full sm:w-260px" size="small" clearable placeholder="名称、路由名或权限码">
          <template #prefix><SvgIcon icon="mdi:magnify" /></template>
        </NInput>
        <NSelect v-model:value="typeFilter" class="w-full sm:w-130px" size="small" :options="typeOptions" />
        <NSelect v-model:value="statusFilter" class="w-full sm:w-130px" size="small" :options="statusOptions" />
        <TableColumnSetting v-model:columns="columnChecks" class="ml-auto" />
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
            :row-key="rowKey"
            :scroll-x="scrollX"
            :pagination="false"
            :theme-overrides="tableThemeOverrides"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">没有匹配的菜单</p>
            </template>
          </NDataTable>
        </div>
      </div>
    </div>

    <MenuFormDialog
      v-model:visible="formVisible"
      :menu="editing"
      :default-parent-id="defaultParentId"
      :menu-tree="formMenuTree"
      :routes="routes"
      @saved="refreshAll"
    />
  </div>
</template>
