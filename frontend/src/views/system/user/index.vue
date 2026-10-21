<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import type { TreeOption } from 'naive-ui';
import {
  deleteUser,
  fetchDeptOptions,
  fetchDeptTree,
  fetchRoleOptions,
  fetchUsers,
  updateUser
} from '@/service/api';
import { useNaivePaginatedTable } from '@/hooks/common/table';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createUserColumns } from './modules/table-columns';
import UserFormDialog from './modules/user-form-dialog.vue';
import UserAuthRoleDialog from './modules/user-auth-role-dialog.vue';

type UserPage = {
  data: Api.User.User[];
  pageNum: number;
  pageSize: number;
  total: number;
};

type StatusFilter = 'all' | 'active' | 'inactive';

/**
 * 用户管理：维护账号、部门、角色与启停状态。
 *
 * 用户量在本项目里很小，列表一次取回后在前端查询和分页，减少管理员连续筛选时的请求；
 * 左侧部门树用于快速按部门圈定范围，行内开关启停账号，批量删除做整页勾选清理。
 */
const authStore = useAuthStore();
const metaStore = useMetaStore();

const allUsers = ref<Api.User.User[]>([]);
const roleOptions = ref<Api.Role.Brief[]>([]);
const deptOptions = ref<Api.Dept.Brief[]>([]);
const deptTree = ref<Api.Dept.Node[]>([]);
const keyword = ref('');
const displayKeyword = ref('');
const phoneKeyword = ref('');
const statusFilter = ref<StatusFilter>('all');
const createdRange = ref<[number, number] | null>(null);
const deptFilter = ref<number | null>(null);
const deptKeyword = ref('');
const treeCollapsed = ref(false);
const treeExpandedKeys = ref<Array<string | number>>([]);
const checkedRowKeys = ref<Array<string | number>>([]);
const refreshing = ref(false);
const formVisible = ref(false);
const editing = ref<Api.User.User | null>(null);
const authRoleVisible = ref(false);
const authRoleTarget = ref<Api.User.User | null>(null);

const ALL_DEPT_KEY = 'all-depts';
const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '启用', value: 'active' },
  { label: '停用', value: 'inactive' }
];

const treeOptions = computed<TreeOption[]>(() => [
  {
    key: ALL_DEPT_KEY,
    label: '全部部门',
    children: toTreeOptions(deptTree.value)
  }
]);

const treeSelectedKeys = computed<Array<string | number>>(() =>
  deptFilter.value == null ? [ALL_DEPT_KEY] : [deptFilter.value]
);

const { columns, data, loading, pagination, mobilePagination, columnChecks, getData } =
  useNaivePaginatedTable<UserPage, Api.User.User>({
    api: async (): Promise<UserPage> => createUserPage(),
    transform: response => response,
    immediate: false,
    columns: () =>
      createUserColumns({
        isSelf,
        onEdit: openEdit,
        onRemove: remove,
        onToggleActive: toggleActive,
        onAssignRole: openAuthRole
      }),
    paginationProps: { pageSizes: [10, 20, 50] }
  });

const scrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

function toTreeOptions(nodes: Api.Dept.Node[]): TreeOption[] {
  return nodes.map(node => ({
    key: node.id,
    label: node.dept_name,
    children: toTreeOptions(node.children)
  }));
}

function collectDeptKeys(nodes: Api.Dept.Node[]): Array<string | number> {
  return nodes.flatMap(node => [
    ...(node.children.length ? [node.id] : []),
    ...collectDeptKeys(node.children)
  ]);
}

/** 部门树取回后默认全部展开（保留用户手动折叠的层级）。 */
watch(deptTree, tree => {
  treeExpandedKeys.value = [ALL_DEPT_KEY, ...collectDeptKeys(tree)];
});

function filterDeptNode(pattern: string, option: TreeOption) {
  if (!pattern) return true;
  const query = pattern.toLocaleLowerCase('zh-CN');
  return String(option.label ?? '')
    .toLocaleLowerCase('zh-CN')
    .includes(query);
}

function createUserPage(): UserPage {
  const nameQuery = keyword.value.trim().toLocaleLowerCase('zh-CN');
  const displayQuery = displayKeyword.value.trim().toLocaleLowerCase('zh-CN');
  const phoneQuery = phoneKeyword.value.trim();
  const [start, end] = createdRange.value ?? [null, null];
  const rangeEnd = end == null ? null : end + 86_399_999;

  let rows = allUsers.value.filter(user => {
    const nameMatched =
      !nameQuery || user.username.toLocaleLowerCase('zh-CN').includes(nameQuery);
    const displayMatched =
      !displayQuery ||
      (user.display_name ?? '').toLocaleLowerCase('zh-CN').includes(displayQuery);
    const phoneMatched = !phoneQuery || (user.phone_number ?? '').includes(phoneQuery);
    const statusMatched =
      statusFilter.value === 'all' ||
      (statusFilter.value === 'active' ? user.is_active : !user.is_active);
    const deptMatched = !deptFilter.value || user.dept_id === deptFilter.value;
    const createdAt = new Date(user.created_at).getTime();
    const createdMatched =
      (start == null || createdAt >= start) && (rangeEnd == null || createdAt <= rangeEnd);
    return (
      nameMatched && displayMatched && phoneMatched && statusMatched && deptMatched && createdMatched
    );
  });

  rows = [...rows].sort((left, right) =>
    String(left.username ?? '').localeCompare(String(right.username ?? ''), 'zh-CN')
  );

  const page = pagination.page ?? 1;
  const pageSize = pagination.pageSize ?? 10;
  const startIndex = (page - 1) * pageSize;
  return {
    data: rows.slice(startIndex, startIndex + pageSize),
    pageNum: page,
    pageSize,
    total: rows.length
  };
}

async function loadReferences() {
  const [{ data: roles }, { data: depts }, { data: tree }] = await Promise.all([
    fetchRoleOptions(),
    fetchDeptOptions(),
    fetchDeptTree()
  ]);
  roleOptions.value = roles ?? [];
  deptOptions.value = depts ?? [];
  deptTree.value = tree ?? [];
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
  await Promise.all([loadReferences(), loadUsers()]);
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

function openAuthRole(user: Api.User.User) {
  authRoleTarget.value = user;
  authRoleVisible.value = true;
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

async function removeSelected() {
  const ids = checkedRowKeys.value
    .map(id => Number(id))
    .filter(id => String(id) !== authStore.userInfo.userId);
  if (!ids.length) {
    window.$message?.info('没有可删除的账号（当前登录的账号不可删除）');
    return;
  }

  window.$dialog?.warning({
    title: '批量删除用户',
    content: `确认删除选中的 ${ids.length} 个用户？账号会被移除，历史记录中的关联人会置空。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      let failed = 0;
      for (const id of ids) {
        const { error } = await deleteUser(id);
        if (error) failed += 1;
      }
      checkedRowKeys.value = [];
      if (failed === ids.length) {
        window.$message?.error('删除失败，请稍后重试');
      } else if (failed) {
        window.$message?.warning(`已删除 ${ids.length - failed} 个，${failed} 个失败`);
      } else {
        window.$message?.success(`已删除 ${ids.length} 个用户`);
      }
      await refreshAll();
    }
  });
}

function handleTreeSelect(keys: Array<string | number>) {
  const key = keys[keys.length - 1];
  deptFilter.value = key === ALL_DEPT_KEY || key == null ? null : Number(key);
  if (pagination.page !== 1) {
    pagination.page = 1;
    return;
  }
  void getData();
}

function handleQuery() {
  void getData();
}

function handleReset() {
  keyword.value = '';
  displayKeyword.value = '';
  phoneKeyword.value = '';
  statusFilter.value = 'all';
  createdRange.value = null;
  deptFilter.value = null;
  checkedRowKeys.value = [];
  void getData();
}

onMounted(refreshAll);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col gap-12px">
    <div class="flex min-h-0 min-w-0 flex-1 gap-12px max-sm:gap-0">
      <aside v-show="!treeCollapsed" class="card flex w-220px shrink-0 flex-col overflow-hidden max-sm:hidden">
        <div class="flex items-center justify-between border-b border-line px-12px py-10px">
          <span class="text-14px font-medium">部门结构</span>
          <NButton quaternary size="small" title="收起面板" @click="treeCollapsed = true">
            <template #icon><SvgIcon icon="mdi:chevron-double-left" /></template>
          </NButton>
        </div>
        <div class="border-b border-line px-12px py-8px">
          <NInput v-model:value="deptKeyword" size="small" clearable placeholder="搜索部门">
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <div class="min-h-0 flex-1 overflow-auto p-8px">
          <NTree
            v-model:expanded-keys="treeExpandedKeys"
            :options="treeOptions"
            :pattern="deptKeyword"
            :filter="filterDeptNode"
            :selected-keys="treeSelectedKeys"
            block-line
            selectable
            @update:selected-keys="handleTreeSelect"
          />
        </div>
      </aside>

      <div class="flex min-h-0 min-w-0 flex-1 flex-col gap-12px">
        <div class="card flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
          <div class="shrink-0 border-b border-line px-16px py-12px max-sm:px-12px">
            <div class="flex flex-wrap items-center justify-between gap-x-8px gap-y-8px">
              <div class="min-w-0">
                <h3 class="m-0 text-14px font-medium text-ink">用户列表</h3>
                <p class="m-0 mt-2px text-12px text-muted">
                  共 {{ allUsers.length }} 条，支持账号、部门、角色与启停状态维护。
                </p>
              </div>
              <div class="flex flex-wrap items-center gap-6px">
                <NButton
                  size="small"
                  type="error"
                  quaternary
                  :disabled="!checkedRowKeys.length"
                  @click="removeSelected"
                >
                  <template #icon><SvgIcon icon="mdi:delete-outline" /></template>
                  批量删除{{ checkedRowKeys.length > 0 ? ` (${checkedRowKeys.length})` : '' }}
                </NButton>
                <NButton type="primary" size="small" @click="openCreate">
                  <template #icon><SvgIcon icon="mdi:account-plus-outline" /></template>
                  新增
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
              <div class="col-span-2 min-w-0 lg:min-w-200px lg:flex-1">
                <div class="flex flex-col gap-5px">
                  <span class="field-label">用户名称</span>
                  <NInput
                    v-model:value="keyword"
                    size="small"
                    clearable
                    placeholder="请输入用户名称"
                    @keyup.enter="handleQuery"
                  />
                </div>
              </div>
              <div class="flex min-w-0 flex-col gap-5px lg:w-180px">
                <span class="field-label">用户昵称</span>
                <NInput
                  v-model:value="displayKeyword"
                  size="small"
                  clearable
                  placeholder="请输入用户昵称"
                  @keyup.enter="handleQuery"
                />
              </div>
              <div class="flex min-w-0 flex-col gap-5px lg:w-180px">
                <span class="field-label">手机号码</span>
                <NInput
                  v-model:value="phoneKeyword"
                  size="small"
                  clearable
                  placeholder="请输入手机号码"
                  @keyup.enter="handleQuery"
                />
              </div>
              <div class="flex min-w-0 flex-col gap-5px lg:w-130px">
                <span class="field-label">状态</span>
                <NSelect v-model:value="statusFilter" size="small" :options="statusOptions" />
              </div>
              <div class="flex min-w-0 flex-col gap-5px lg:w-260px">
                <span class="field-label">创建时间</span>
                <NDatePicker v-model:value="createdRange" type="daterange" size="small" clearable />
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
                  <p class="m-0 py-16px text-center text-12px text-muted">没有匹配的用户</p>
                </template>
              </NDataTable>
            </div>

            <footer class="mt-12px flex flex-wrap items-center gap-10px">
              <NPagination v-if="pagination.itemCount" v-bind="mobilePagination" class="ml-auto" />
            </footer>
          </div>
        </div>
      </div>
    </div>

    <UserFormDialog
      v-model:visible="formVisible"
      :user="editing"
      :role-options="roleOptions"
      :dept-options="deptOptions"
      @saved="refreshAll"
    />
    <UserAuthRoleDialog
      v-model:visible="authRoleVisible"
      :user="authRoleTarget"
      :role-options="roleOptions"
      @saved="refreshAll"
    />
  </div>
</template>