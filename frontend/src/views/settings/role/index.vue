<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { DataTableSortState } from 'naive-ui';
import { deleteRole, fetchDeptOptions, fetchMenuTree, fetchRoles } from '@/service/api';
import { useNaivePaginatedTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createRoleColumns } from './modules/table-columns';
import RoleFormDialog from './modules/role-form-dialog.vue';

type RolePage = {
  data: Api.Role.Role[];
  pageNum: number;
  pageSize: number;
  total: number;
};

type RoleSortKey = 'role_name' | 'role_key' | 'role_sort' | 'status' | 'user_count';

const allRoles = ref<Api.Role.Role[]>([]);
const menuTree = ref<Api.Menu.Node[]>([]);
const deptOptions = ref<Api.Dept.Brief[]>([]);
const keyword = ref('');
const statusFilter = ref<'all' | '0' | '1'>('all');
const refreshing = ref(false);
const sortState = ref<{ key: RoleSortKey; order: 'ascend' | 'descend' } | null>(null);
const formVisible = ref(false);
const editing = ref<Api.Role.Role | null>(null);

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];
const dataScopeLabels: Record<string, string> = {
  '1': '全部数据',
  '2': '自定义部门',
  '3': '本部门',
  '4': '本部门及以下',
  '5': '仅本人',
  '6': '本部门及以下或本人'
};

const { columns, data, loading, pagination, mobilePagination, columnChecks, getData } =
  useNaivePaginatedTable<RolePage, Api.Role.Role>({
    api: async (): Promise<RolePage> => createRolePage(),
    transform: response => response,
    immediate: false,
    columns: () =>
      createRoleColumns({
        rowNumberOf,
        sortOrderOf,
        dataScopeLabel: value => dataScopeLabels[value] ?? value,
        onEdit: openEdit,
        onRemove: remove
      }),
    paginationProps: { pageSizes: [10, 20, 50] }
  });

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;
  return (page - 1) * pageSize + rowIndex + 1;
}

function sortOrderOf(key: RoleSortKey) {
  return sortState.value?.key === key ? sortState.value.order : false;
}

function createRolePage(): RolePage {
  const query = keyword.value.trim().toLocaleLowerCase('zh-CN');
  let rows = allRoles.value.filter(role => {
    const keywordMatched =
      !query ||
      role.role_name.toLocaleLowerCase('zh-CN').includes(query) ||
      role.role_key.toLocaleLowerCase('zh-CN').includes(query);
    const statusMatched = statusFilter.value === 'all' || role.status === statusFilter.value;
    return keywordMatched && statusMatched;
  });

  if (sortState.value) {
    const { key, order } = sortState.value;
    const direction = order === 'ascend' ? 1 : -1;
    rows = [...rows].sort((left, right) => {
      if (key === 'role_sort' || key === 'user_count') {
        return (Number(left[key]) - Number(right[key])) * direction;
      }
      return String(left[key] ?? '').localeCompare(String(right[key] ?? ''), 'zh-CN') * direction;
    });
  }

  const page = pagination.page ?? 1;
  const pageSize = pagination.pageSize ?? 10;
  const start = (page - 1) * pageSize;
  return {
    data: rows.slice(start, start + pageSize),
    pageNum: page,
    pageSize,
    total: rows.length
  };
}

async function loadRoles() {
  refreshing.value = true;
  try {
    const { data: roles } = await fetchRoles();
    allRoles.value = roles ?? [];
    const maxPage = Math.max(Math.ceil(allRoles.value.length / (pagination.pageSize ?? 10)), 1);
    if ((pagination.page ?? 1) > maxPage) {
      pagination.page = maxPage;
      return;
    }
    await getData();
  } finally {
    refreshing.value = false;
  }
}

async function loadReferences() {
  const [{ data: menus }, { data: depts }] = await Promise.all([
    fetchMenuTree(),
    fetchDeptOptions()
  ]);
  menuTree.value = menus ?? [];
  deptOptions.value = depts ?? [];
}

async function loadAll() {
  await Promise.all([loadReferences(), loadRoles()]);
}

function rowKey(row: Api.Role.Role) {
  return row.id;
}

function openCreate() {
  editing.value = null;
  formVisible.value = true;
}

function openEdit(role: Api.Role.Role) {
  editing.value = role;
  formVisible.value = true;
}

function remove(role: Api.Role.Role) {
  window.$dialog?.warning({
    title: '删除角色',
    content: `确认删除角色「${role.role_name}」？已分配给用户的角色不能删除。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteRole(role.id);
      if (error) return;

      window.$message?.success('已删除');
      await loadRoles();
    }
  });
}

function handleSorter(sorter: DataTableSortState | DataTableSortState[] | null) {
  const nextSorter = Array.isArray(sorter) ? sorter[0] : sorter;
  const columnKey = nextSorter?.columnKey as RoleSortKey | undefined;
  if (!columnKey || !nextSorter?.order) {
    sortState.value = null;
  } else {
    sortState.value = { key: columnKey, order: nextSorter.order };
  }

  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }
  void getData();
}

watch([keyword, statusFilter], async () => {
  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }
  await getData();
});

onMounted(loadAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <PageHeader>
      <template #left>
        <span class="text-12px text-muted">角色决定菜单权限与数据范围</span>
      </template>
      <template #actions>
        <NButton type="primary" size="small" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:shield-plus-outline" /></template>
          新建角色
        </NButton>
      </template>
    </PageHeader>

    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NInput v-model:value="keyword" class="w-full sm:w-260px" size="small" clearable placeholder="角色名称或标识">
          <template #prefix><SvgIcon icon="mdi:magnify" /></template>
        </NInput>
        <NSelect v-model:value="statusFilter" class="w-full sm:w-130px" size="small" :options="statusOptions" />
        <TableColumnSetting v-model:columns="columnChecks" class="ml-auto" />
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            remote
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
            @update:sorter="handleSorter"
          >
            <template #empty>
              <p class="m-0 py-16px text-center text-12px text-muted">没有匹配的角色</p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </div>

    <RoleFormDialog
      v-model:visible="formVisible"
      :role="editing"
      :menu-tree="menuTree"
      :dept-options="deptOptions"
      @saved="loadAll"
    />
  </div>
</template>
