<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { watchDebounced } from '@vueuse/core';
import {
  deleteRole,
  fetchDeptOptions,
  fetchRoleMenuOptions,
  fetchRoles,
  updateRole
} from '@/service/api';
import { isProtectedAdminRole } from '@/constants/rbac';
import { useAuth } from '@/hooks/business/auth';
import { useNaivePaginatedTable } from '@/hooks/common/table';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createRoleColumns } from './modules/table-columns';
import RoleFormDialog from './modules/role-form-dialog.vue';
import RolePermissionDialog from './modules/role-permission-dialog.vue';
import RoleUsersDialog from './modules/role-users-dialog.vue';

type RolePage = {
  data: Api.Role.Role[];
  pageNum: number;
  pageSize: number;
  total: number;
};

const allRoles = ref<Api.Role.Role[]>([]);
const menuTree = ref<Api.Menu.Node[]>([]);
const deptOptions = ref<Api.Dept.Brief[]>([]);
const keyword = ref('');
const statusFilter = ref<'all' | '0' | '1'>('all');
const refreshing = ref(false);
const referencesLoading = ref(false);
const referencesReady = ref(false);
const checkedRowKeys = ref<Array<string | number>>([]);
const formVisible = ref(false);
const editing = ref<Api.Role.Role | null>(null);
const permissionVisible = ref(false);
const permissionTarget = ref<Api.Role.Role | null>(null);
const usersVisible = ref(false);
const usersTarget = ref<Api.Role.Role | null>(null);
const { hasAuth } = useAuth();

const canAdd = computed(() => hasAuth('system:role:add'));
const canEdit = computed(() => hasAuth('system:role:edit'));
const canRemove = computed(() => hasAuth('system:role:remove'));
const canAssign = computed(() => hasAuth('system:role:assign'));
const canAssignUsers = computed(() => hasAuth('system:role:member'));

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '正常', value: '0' },
  { label: '停用', value: '1' }
];

const canReset = computed(
  () => Boolean(keyword.value.trim()) || statusFilter.value !== 'all'
);

const selectedRole = computed(() => {
  if (checkedRowKeys.value.length !== 1) return null;
  const selectedId = Number(checkedRowKeys.value[0]);
  return allRoles.value.find(role => role.id === selectedId) ?? null;
});

const filteredRoles = computed(() => {
  const nameQuery = keyword.value.trim().toLocaleLowerCase('zh-CN');

  return allRoles.value
    .filter(role => {
      const nameMatched =
        !nameQuery || role.role_name.toLocaleLowerCase('zh-CN').includes(nameQuery);
      const statusMatched =
        statusFilter.value === 'all' || role.status === statusFilter.value;
      return nameMatched && statusMatched;
    })
    .sort((left, right) => left.role_sort - right.role_sort);
});

const { columns, data, loading, pagination, mobilePagination, getData } =
  useNaivePaginatedTable<RolePage, Api.Role.Role>({
    api: async (): Promise<RolePage> => createRolePage(),
    transform: response => response,
    immediate: false,
    columns: () =>
      createRoleColumns({
        canEdit: canEdit.value,
        canRemove: canRemove.value,
        canAssign: canAssign.value,
        canAssignUsers: canAssignUsers.value,
        hasSelection: canEdit.value || canRemove.value,
        onEdit: openEdit,
        onRemove: remove,
        onToggleStatus: toggleStatus,
        onAssignPermission: openPermission,
        onAssignUsers: openUsers
      }),
    paginationProps: { pageSizes: [10, 20, 50] }
  });

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function createRolePage(): RolePage {
  const page = pagination.page ?? 1;
  const pageSize = pagination.pageSize ?? 10;
  const startIndex = (page - 1) * pageSize;
  return {
    data: filteredRoles.value.slice(startIndex, startIndex + pageSize),
    pageNum: page,
    pageSize,
    total: filteredRoles.value.length
  };
}

async function loadRoles() {
  refreshing.value = true;
  try {
    const { data: roles } = await fetchRoles();
    allRoles.value = roles ?? [];
    const pageSize = pagination.pageSize ?? 10;
    const maxPage = Math.max(Math.ceil(filteredRoles.value.length / pageSize), 1);
    if ((pagination.page ?? 1) > maxPage) {
      pagination.page = maxPage;
    }
    await getData();
  } finally {
    refreshing.value = false;
  }
}

async function loadReferences() {
  referencesLoading.value = true;
  referencesReady.value = false;
  try {
    const [deptResult, menuResult] = await Promise.all([
      fetchDeptOptions(),
      canAssign.value ? fetchRoleMenuOptions() : Promise.resolve(null)
    ]);
    if (!deptResult.error) {
      deptOptions.value = deptResult.data ?? [];
    }
    if (menuResult && !menuResult.error) {
      menuTree.value = menuResult.data ?? [];
    }
    referencesReady.value =
      !deptResult.error && (!canAssign.value || Boolean(menuResult && !menuResult.error));
  } finally {
    referencesLoading.value = false;
  }
}

async function loadAll() {
  await Promise.all([loadReferences(), loadRoles()]);
}

watchDebounced(
  [keyword, statusFilter],
  () => {
    checkedRowKeys.value = [];
    if (pagination.page !== 1) {
      pagination.page = 1;
    }
    void getData();
  },
  { debounce: 300, maxWait: 1000 }
);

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

function editSelected() {
  if (selectedRole.value) openEdit(selectedRole.value);
}

function openPermission(role: Api.Role.Role) {
  if (!referencesReady.value) {
    window.$message?.warning(
      referencesLoading.value ? '权限数据加载中，请稍后重试' : '权限数据加载失败，请刷新页面后重试'
    );
    return;
  }
  permissionTarget.value = role;
  permissionVisible.value = true;
}

function openUsers(role: Api.Role.Role) {
  usersTarget.value = role;
  usersVisible.value = true;
}

function remove(role: Api.Role.Role) {
  if (isProtectedAdminRole(role.role_key)) {
    window.$message?.warning('系统管理员角色不能删除');
    return;
  }
  window.$dialog?.warning({
    title: '删除角色',
    content: `确认删除角色「${role.role_name}」？已分配的用户会同步失去该角色带来的权限。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteRole(role.id);
      if (error) return;

      checkedRowKeys.value = checkedRowKeys.value.filter(
        key => String(key) !== String(role.id)
      );
      window.$message?.success('已删除');
      await loadRoles();
    }
  });
}

function toggleStatus(role: Api.Role.Role) {
  if (isProtectedAdminRole(role.role_key)) {
    window.$message?.warning('系统管理员角色不能停用');
    return;
  }
  const nextActive = role.status === '1';
  window.$dialog?.warning({
    title: nextActive ? '启用角色' : '停用角色',
    content: nextActive
      ? `确认启用角色「${role.role_name}」？启用后该角色下的用户恢复完整权限。`
      : `确认停用角色「${role.role_name}」？停用后该角色下的用户将无法使用其权限。`,
    positiveText: nextActive ? '确认启用' : '确认停用',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await updateRole(role.id, { status: nextActive ? '0' : '1' });
      if (error) return;

      window.$message?.success(nextActive ? '已启用' : '已停用');
      await loadRoles();
    }
  });
}

async function removeChecked() {
  const selected = allRoles.value.filter(role => checkedRowKeys.value.includes(role.id));
  if (!selected.length) {
    window.$message?.warning('请先勾选要删除的角色');
    return;
  }
  if (selected.some(role => isProtectedAdminRole(role.role_key))) {
    window.$message?.warning('系统管理员角色不能删除，请取消勾选');
    return;
  }

  window.$dialog?.warning({
    title: '批量删除角色',
    content: `确认删除选中的 ${selected.length} 个角色？已分配的用户会同步失去这些角色带来的权限。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      let failed = 0;
      for (const role of selected) {
        const { error } = await deleteRole(role.id);
        if (error) failed += 1;
      }
      checkedRowKeys.value = [];
      if (failed === selected.length) {
        window.$message?.error('删除失败，请稍后重试');
      } else if (failed) {
        window.$message?.warning(`已删除 ${selected.length - failed} 个，${failed} 个未能删除`);
      } else {
        window.$message?.success(`已删除 ${selected.length} 个角色`);
      }
      await loadRoles();
    }
  });
}

function handleReset() {
  keyword.value = '';
  statusFilter.value = 'all';
  checkedRowKeys.value = [];
}

onMounted(loadAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col gap-12px">
    <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
      <div class="shrink-0 border-b border-line px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-center justify-between gap-x-8px gap-y-8px">
          <div class="min-w-0">
            <h3 class="m-0 text-14px font-medium text-ink">角色列表</h3>
            <p class="m-0 mt-2px text-12px text-muted">
              共 {{ filteredRoles.length }} 条，支持菜单权限、数据权限与用户分配。
            </p>
          </div>
          <div class="flex flex-wrap items-center gap-6px">
            <NButton v-if="canAdd" type="primary" size="small" @click="openCreate">
              <template #icon><SvgIcon icon="mdi:plus" /></template>
              新增
            </NButton>
            <NButton
              v-if="canEdit"
              secondary
              size="small"
              :disabled="!selectedRole"
              @click="editSelected"
            >
              <template #icon><SvgIcon icon="mdi:pencil-outline" /></template>
              修改
            </NButton>
            <NButton
              v-if="canRemove"
              type="error"
              quaternary
              size="small"
              :disabled="!checkedRowKeys.length"
              @click="removeChecked"
            >
              <template #icon><SvgIcon icon="mdi:trash-can-outline" /></template>
              批量删除{{ checkedRowKeys.length ? ` (${checkedRowKeys.length})` : '' }}
            </NButton>
          </div>
        </div>
      </div>

      <div class="shrink-0 px-16px py-12px max-sm:px-12px">
        <div class="flex flex-wrap items-center gap-x-16px gap-y-10px">
          <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
            <span class="shrink-0 text-12px text-muted whitespace-nowrap">角色名称</span>
            <NInput
              v-model:value="keyword"
              class="w-200px max-sm:min-w-0 max-sm:flex-1"
              size="small"
              clearable
              placeholder="请输入角色名称"
            />
          </div>
          <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
            <span class="shrink-0 text-12px text-muted whitespace-nowrap">状态</span>
            <NSelect
              v-model:value="statusFilter"
              class="w-120px max-sm:min-w-0 max-sm:flex-1"
              size="small"
              :options="statusOptions"
            />
          </div>
          <NButton
            class="max-sm:w-full"
            size="small"
            secondary
            :disabled="!canReset"
            @click="handleReset"
          >
            <template #icon><SvgIcon icon="mdi:backup-restore" /></template>
            重置筛选
          </NButton>
        </div>
      </div>

      <div class="flex min-h-0 flex-1 flex-col px-16px pb-16px pt-14px max-sm:px-12px">
        <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
          <NDataTable
            v-model:checked-row-keys="checkedRowKeys"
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
      :protected-role="isProtectedAdminRole(editing?.role_key)"
      @saved="loadAll"
    />
    <RolePermissionDialog
      v-model:visible="permissionVisible"
      :role="permissionTarget"
      :menu-tree="menuTree"
      :dept-options="deptOptions"
      @saved="loadAll"
    />
    <RoleUsersDialog
      v-if="canAssignUsers"
      v-model:visible="usersVisible"
      :role="usersTarget"
      @saved="loadAll"
    />
  </div>
</template>
