<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { deleteMenu, fetchMenuRoutes, fetchMenuTree } from '@/service/api';
import { useNaiveTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createMenuColumns } from './modules/table-columns';
import MenuFormDialog from './modules/menu-form-dialog.vue';

const keyword = ref('');
const statusFilter = ref<'all' | '0' | '1'>('all');
const refreshing = ref(false);
const formMenuTree = ref<Api.Menu.Node[]>([]);
const routes = ref<Record<string, { path: string; component: string }>>({});
const formVisible = ref(false);
const editing = ref<Api.Menu.Node | null>(null);
const defaultParentId = ref<number | null>(null);
const expandedRowKeys = ref<Array<string | number>>([]);
/** 参考 plus-ui 的菜单页：树默认折叠，需要时手动展开。 */
const isExpandAll = ref(false);

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];

const { columns, data, loading, columnChecks, getData } = useNaiveTable<
  Awaited<ReturnType<typeof fetchMenuTree>>,
  Api.Menu.Node
>({
  api: () =>
    fetchMenuTree({
      keyword: keyword.value || undefined,
      status: statusFilter.value === 'all' ? undefined : statusFilter.value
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

const totalCount = computed(() => countNodes(data.value));

function countNodes(nodes: Api.Menu.Node[]): number {
  return nodes.reduce((sum, node) => sum + 1 + countNodes(node.children), 0);
}

function collectExpandedKeys(nodes: Api.Menu.Node[]): number[] {
  return nodes.flatMap(node => [
    ...(node.children.length ? [node.id] : []),
    ...collectExpandedKeys(node.children)
  ]);
}

/** 搜索、筛选或刷新后按当前展开状态维持树的展开层级。 */
watch(data, rows => {
  if (isExpandAll.value) {
    expandedRowKeys.value = collectExpandedKeys(rows);
  }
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

function toggleExpandAll() {
  isExpandAll.value = !isExpandAll.value;
  expandedRowKeys.value = isExpandAll.value ? collectExpandedKeys(data.value) : [];
}

function handleQuery() {
  void getData();
}

function handleReset() {
  keyword.value = '';
  statusFilter.value = 'all';
  void getData();
}

onMounted(refreshAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col gap-12px">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="shrink-0 border-b border-line px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-center justify-between gap-x-8px gap-y-8px">
          <div class="min-w-0">
            <h3 class="m-0 text-14px font-medium text-ink">菜单列表</h3>
            <p class="m-0 mt-2px text-12px text-muted">
              共 {{ totalCount }} 条，支持菜单树形层级维护、权限标识与组件路径配置。
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-6px">
            <NButton type="primary" size="small" @click="openCreate">
              <template #icon><SvgIcon icon="mdi:menu-open" /></template>
              新增
            </NButton>
            <NButton quaternary size="small" @click="toggleExpandAll">
              <template #icon>
                <SvgIcon :icon="isExpandAll ? 'mdi:unfold-less-horizontal' : 'mdi:unfold-more-horizontal'" />
              </template>
              展开/折叠
            </NButton>
            <NButton quaternary size="small" title="刷新" @click="refreshAll">
              <template #icon><SvgIcon icon="mdi:refresh" /></template>
            </NButton>
            <TableColumnSetting v-model:columns="columnChecks" />
          </div>
        </div>
      </div>
      <div class="shrink-0 px-16px py-12px max-sm:px-12px">
        <div class="grid grid-cols-2 items-end gap-x-12px gap-y-10px lg:flex lg:flex-wrap">
          <div class="col-span-2 min-w-0 lg:min-w-260px lg:flex-1">
            <div class="flex flex-col gap-5px">
              <span class="field-label">菜单名称</span>
              <NInput
                v-model:value="keyword"
                size="small"
                clearable
                placeholder="请输入菜单名称"
                @keyup.enter="handleQuery"
              />
            </div>
          </div>
          <div class="flex min-w-0 flex-col gap-5px lg:w-140px">
            <span class="field-label">状态</span>
            <NSelect v-model:value="statusFilter" size="small" :options="statusOptions" />
          </div>
          <div class="col-span-2 flex items-center gap-8px lg:ml-auto">
            <NButton type="primary" size="small" @click="handleQuery">搜索</NButton>
            <NButton size="small" @click="handleReset">重置</NButton>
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