<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { DataTableSortState, TreeSelectOption } from 'naive-ui';
import { deleteUser, fetchDeptOptions, fetchRoleOptions, fetchUsers, updateUser } from '@/service/api';
import { useNaivePaginatedTable } from '@/hooks/common/table';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createUserColumns } from './modules/table-columns';
import UserFormDialog from './modules/user-form-dialog.vue';

type UserPage = {
  data: Api.User.User[];
  pageNum: number;
  pageSize: number;
  total: number;
};

type UserSortKey = 'username' | 'display_name' | 'dept_name' | 'is_active' | 'login_date';
type StatusFilter = 'all' | 'active' | 'inactive';

/**
 * 用户管理：维护账号、部门、角色与启停状态。
 *
 * 用户量在本项目里很小，列表一次取回后在前端查询、排序和分页，减少管理员连续筛选时的请求。
 */
const authStore = useAuthStore();
const metaStore = useMetaStore();

const allUsers = ref<Api.User.User[]>([]);
const roleOptions = ref<Api.Role.Brief[]>([]);
const deptOptions = ref<Api.Dept.Brief[]>([]);
const keyword = ref('');
const statusFilter = ref<StatusFilter>('all');
const roleFilter = ref<number | null>(null);
const deptFilter = ref<number | null>(null);
const refreshing = ref(false);
const sortState = ref<{ key: UserSortKey; order: 'ascend' | 'descend' } | null>(null);
const formVisible = ref(false);
const editing = ref<Api.User.User | null>(null);

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '启用', value: 'active' },
  { label: '停用', value: 'inactive' }
];

const deptSelectOptions = computed(() => toDeptOptions(deptOptions.value));
const roleSelectOptions = computed(() => roleOptions.value.map(role => ({ label: role.role_name, value: role.id })));
const { columns, data, loading, pagination, mobilePagination, columnChecks, getData } =
  useNaivePaginatedTable<UserPage, Api.User.User>({
    api: async (): Promise<UserPage> => createUserPage(),
    transform: response => response,
    immediate: false,
    columns: () =>
      createUserColumns({
        rowNumberOf,
        sortOrderOf,
        isSelf,
        onEdit: openEdit,
        onRemove: remove,
        onToggleActive: toggleActive
      }),
    paginationProps: { pageSizes: [10, 20, 50] }
  });

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => ({
    label: node.dept_name,
    key: node.id,
    children: toDeptOptions(node.children)
  }));
}

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = pagination;
  return (page - 1) * pageSize + rowIndex + 1;
}

function sortOrderOf(key: UserSortKey) {
  return sortState.value?.key === key ? sortState.value.order : false;
}

function createUserPage(): UserPage {
  const query = keyword.value.trim().toLocaleLowerCase('zh-CN');
  let rows = allUsers.value.filter(user => {
    const keywordMatched =
      !query ||
      [user.username, user.display_name, user.email, user.phone_number, user.dept_name]
        .filter(Boolean)
        .some(value => String(value).toLocaleLowerCase('zh-CN').includes(query));
    const statusMatched =
      statusFilter.value === 'all' ||
      (statusFilter.value === 'active' ? user.is_active : !user.is_active);
    const roleMatched = !roleFilter.value || user.roles.some(role => role.id === roleFilter.value);
    const deptMatched = !deptFilter.value || user.dept_id === deptFilter.value;
    return keywordMatched && statusMatched && roleMatched && deptMatched;
  });

  if (sortState.value) {
    const { key, order } = sortState.value;
    const direction = order === 'ascend' ? 1 : -1;
    rows = [...rows].sort((left, right) => {
      if (key === 'is_active') {
        return (Number(left.is_active) - Number(right.is_active)) * direction;
      }
      if (key === 'login_date') {
        return ((left.login_date ?? '').localeCompare(right.login_date ?? '')) * direction;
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

async function loadOptions() {
  const [{ data: roles }, { data: depts }] = await Promise.all([
    fetchRoleOptions(),
    fetchDeptOptions()
  ]);
  roleOptions.value = roles ?? [];
  deptOptions.value = depts ?? [];
}

async function loadUsers() {
  refreshing.value = true;
  try {
    const { data: users } = await fetchUsers({ include_inactive: true });
    allUsers.value = users ?? [];
    const pageSize = pagination.pageSize ?? 10;
    const maxPage = Math.max(Math.ceil(allUsers.value.length / pageSize), 1);
    if ((pagination.page ?? 1) > maxPage) {
      pagination.page = maxPage;
      return;
    }
    await getData();
  } finally {
    refreshing.value = false;
  }
}

async function refreshAll() {
  await metaStore.load(true);
  await Promise.all([loadOptions(), loadUsers()]);
}

function rowKey(row: Api.User.User) {
  return row.id;
}

function isSelf(row: Api.User.User) {
  return String(row.id) === authStore.userInfo.userId;
}

function openCreate() {
  editing.value = null;
  formVisible.value = true;
}

function openEdit(user: Api.User.User) {
  editing.value = user;
  formVisible.value = true;
}

function toggleActive(user: Api.User.User) {
  const nextActive = !user.is_active;
  window.$dialog?.warning({
    title: nextActive ? '启用用户' : '停用用户',
    content: nextActive
      ? `确认启用用户「${user.display_name}」？启用后该账号可以重新登录。`
      : `确认停用用户「${user.display_name}」？停用后该账号将无法登录，历史记录会保留。`,
    positiveText: nextActive ? '确认启用' : '确认停用',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await updateUser(user.id, { is_active: nextActive });
      if (error) return;

      window.$message?.success(nextActive ? '已启用' : '已停用');
      await refreshAll();
    }
  });
}

function remove(user: Api.User.User) {
  window.$dialog?.warning({
    title: '删除用户',
    content: `确认删除用户「${user.display_name}」？账号会被移除，历史记录中的关联人会置空。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteUser(user.id);
      if (error) return;

      window.$message?.success('已删除');
      await refreshAll();
    }
  });
}

function handleSorter(sorter: DataTableSortState | DataTableSortState[] | null) {
  const nextSorter = Array.isArray(sorter) ? sorter[0] : sorter;
  const columnKey = nextSorter?.columnKey as UserSortKey | undefined;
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

watch([keyword, statusFilter, roleFilter, deptFilter], async () => {
  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }
  await getData();
});

onMounted(async () => {
  await loadOptions();
  await loadUsers();
});
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col">
    <PageHeader>
      <template #left>
        <span class="text-12px text-muted">账号、部门与角色统一维护</span>
      </template>
      <template #actions>
        <NButton type="primary" size="small" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:account-plus-outline" /></template>
          新建用户
        </NButton>
      </template>
    </PageHeader>

    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="flex shrink-0 flex-wrap items-center gap-x-10px gap-y-8px border-b border-line px-16px py-12px">
        <NInput v-model:value="keyword" class="w-full sm:w-240px" size="small" clearable placeholder="账号、姓名、手机号">
          <template #prefix><SvgIcon icon="mdi:magnify" /></template>
        </NInput>
        <NTreeSelect
          v-model:value="deptFilter"
          class="w-full sm:w-180px"
          size="small"
          clearable
          placeholder="全部部门"
          :options="deptSelectOptions"
        />
        <NSelect v-model:value="roleFilter" class="w-full sm:w-150px" size="small" clearable placeholder="全部角色" :options="roleSelectOptions" />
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
              <p class="m-0 py-16px text-center text-12px text-muted">没有匹配的用户</p>
            </template>
          </NDataTable>
        </div>

        <footer class="mt-12px flex flex-wrap items-center gap-10px">
          <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
        </footer>
      </div>
    </div>

    <UserFormDialog
      v-model:visible="formVisible"
      :user="editing"
      :role-options="roleOptions"
      :dept-options="deptOptions"
      @saved="refreshAll"
    />
  </div>
</template>
