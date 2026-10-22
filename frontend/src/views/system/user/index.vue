<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import { watchDebounced } from '@vueuse/core';
import type { TreeOption } from 'naive-ui';
import {
  deleteUser,
  fetchDeptOptions,
  fetchRoleOptions,
  fetchUsers,
  updateUser
} from '@/service/api';
import { isProtectedAdminUser } from '@/constants/rbac';
import { useAuth } from '@/hooks/business/auth';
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

const DEFAULT_SIDEBAR_WIDTH = 220;
const MIN_SIDEBAR_WIDTH = 180;
const MAX_SIDEBAR_WIDTH = 360;
const SIDEBAR_KEYBOARD_STEP = 16;

const allUsers = ref<Api.User.User[]>([]);
const roleOptions = ref<Api.Role.Brief[]>([]);
const deptOptions = ref<Api.Dept.Brief[]>([]);
const keyword = ref('');
const statusFilter = ref<StatusFilter>('all');
const deptFilter = ref<number | null>(null);
const deptKeyword = ref('');
const treeExpandedKeys = ref<Array<string | number>>([]);
const checkedRowKeys = ref<Array<string | number>>([]);
const refreshing = ref(false);
const formVisible = ref(false);
const editing = ref<Api.User.User | null>(null);
const authRoleVisible = ref(false);
const authRoleTarget = ref<Api.User.User | null>(null);
const sidebarWidth = ref(DEFAULT_SIDEBAR_WIDTH);
const resizingSidebar = ref(false);
const { hasAuth } = useAuth();

const canAdd = computed(() => hasAuth('system:user:add'));
const canEdit = computed(() => hasAuth('system:user:edit'));
const canRemove = computed(() => hasAuth('system:user:remove'));
const canAssignRoles = computed(() => hasAuth('system:role:member'));

const tableThemeOverrides = { borderColor: 'var(--th-line)' };
const statusOptions = [
  { label: '全部状态', value: 'all' },
  { label: '启用', value: 'active' },
  { label: '停用', value: 'inactive' }
];

let resizeStartX = 0;
let resizeStartWidth = 0;
let previousBodyCursor = '';
let previousBodyUserSelect = '';

const treeOptions = computed<TreeOption[]>(() => toTreeOptions(deptOptions.value));

const treeSelectedKeys = computed<Array<string | number>>(() =>
  deptFilter.value == null ? [] : [deptFilter.value]
);
const selectedDeptIds = computed(() =>
  deptFilter.value == null
    ? null
    : collectDeptSubtreeIds(deptOptions.value, deptFilter.value)
);

const { columns, data, loading, pagination, mobilePagination, getData } =
  useNaivePaginatedTable<UserPage, Api.User.User>({
    api: async (): Promise<UserPage> => createUserPage(),
    transform: response => response,
    immediate: false,
    columns: () =>
      createUserColumns({
        canEdit: canEdit.value,
        canRemove: canRemove.value,
        canAssignRole: canAssignRoles.value,
        hasSelection: canRemove.value,
        isSelf,
        isProtectedAdmin: isProtectedAdminUser,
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

const canReset = computed(
  () =>
    Boolean(keyword.value.trim()) || statusFilter.value !== 'all' || deptFilter.value !== null
);

const filteredUsers = computed(() => {
  const query = keyword.value.trim().toLocaleLowerCase('zh-CN');

  return allUsers.value
    .filter(user => {
      const keywordMatched =
        !query ||
        [user.username, user.display_name, user.phone_number, user.email]
          .filter(Boolean)
          .some(value => String(value).toLocaleLowerCase('zh-CN').includes(query));
      const statusMatched =
        statusFilter.value === 'all' ||
        (statusFilter.value === 'active' ? user.is_active : !user.is_active);
      const deptMatched =
        selectedDeptIds.value == null ||
        (user.dept_id != null && selectedDeptIds.value.has(user.dept_id));
      return keywordMatched && statusMatched && deptMatched;
    })
    .sort((left, right) =>
      String(left.username ?? '').localeCompare(String(right.username ?? ''), 'zh-CN')
    );
});

function toTreeOptions(nodes: Api.Dept.Brief[]): TreeOption[] {
  return nodes.map(node => ({
    key: node.id,
    label: node.status === '1' ? `${node.dept_name}（停用）` : node.dept_name,
    ...(node.children.length ? { children: toTreeOptions(node.children) } : {})
  }));
}

function collectDeptKeys(nodes: Api.Dept.Brief[]): Array<string | number> {
  return nodes.flatMap(node => [
    ...(node.children.length ? [node.id] : []),
    ...collectDeptKeys(node.children)
  ]);
}

function collectDeptSubtreeIds(nodes: Api.Dept.Brief[], rootId: number): Set<number> {
  const root = findDept(nodes, rootId);
  return new Set(root ? collectDeptIds(root) : []);
}

function findDept(nodes: Api.Dept.Brief[], deptId: number): Api.Dept.Brief | null {
  for (const node of nodes) {
    if (node.id === deptId) return node;
    const child = findDept(node.children, deptId);
    if (child) return child;
  }
  return null;
}

function collectDeptIds(node: Api.Dept.Brief): number[] {
  return [node.id, ...node.children.flatMap(child => collectDeptIds(child))];
}

/** 部门树取回后默认全部展开（保留用户手动折叠的层级）。 */
watch(deptOptions, tree => {
  treeExpandedKeys.value = collectDeptKeys(tree);
});

function filterDeptNode(pattern: string, option: TreeOption) {
  if (!pattern) return true;
  const query = pattern.toLocaleLowerCase('zh-CN');
  return String(option.label ?? '')
    .toLocaleLowerCase('zh-CN')
    .includes(query);
}

function createUserPage(): UserPage {
  const page = pagination.page ?? 1;
  const pageSize = pagination.pageSize ?? 10;
  const startIndex = (page - 1) * pageSize;
  return {
    data: filteredUsers.value.slice(startIndex, startIndex + pageSize),
    pageNum: page,
    pageSize,
    total: filteredUsers.value.length
  };
}

async function loadReferences() {
  const [{ data: depts }, roleResult] = await Promise.all([
    fetchDeptOptions(),
    canAssignRoles.value ? fetchRoleOptions() : Promise.resolve(null)
  ]);
  roleOptions.value = roleResult?.data ?? [];
  deptOptions.value = depts ?? [];
}

async function loadUsers() {
  refreshing.value = true;
  try {
    const { data: users } = await fetchUsers({ include_inactive: true });
    allUsers.value = users ?? [];
    const pageSize = pagination.pageSize ?? 10;
    const maxPage = Math.max(Math.ceil(filteredUsers.value.length / pageSize), 1);
    if ((pagination.page ?? 1) > maxPage) {
      pagination.page = maxPage;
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
  if (isProtectedAdminUser(user)) {
    window.$message?.warning('系统管理员账号不能停用');
    return;
  }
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
  if (isProtectedAdminUser(user)) {
    window.$message?.warning('系统管理员账号不能删除');
    return;
  }
  window.$dialog?.warning({
    title: '删除用户',
    content: `确认删除用户「${user.display_name}」？账号会被移除，历史记录中的关联人会置空。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteUser(user.id);
      if (error) return;

      checkedRowKeys.value = checkedRowKeys.value.filter(
        key => String(key) !== String(user.id)
      );
      window.$message?.success('已删除');
      await refreshAll();
    }
  });
}

async function removeSelected() {
  const ids = checkedRowKeys.value
    .map(id => Number(id))
    .filter(id => {
      if (String(id) === authStore.userInfo.userId) return false;
      const user = allUsers.value.find(item => item.id === Number(id));
      return !user || !isProtectedAdminUser(user);
    });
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
  deptFilter.value = key == null ? null : Number(key);
}

function handleReset() {
  keyword.value = '';
  statusFilter.value = 'all';
  deptFilter.value = null;
}

function clampSidebarWidth(width: number) {
  return Math.min(MAX_SIDEBAR_WIDTH, Math.max(MIN_SIDEBAR_WIDTH, width));
}

function handleSidebarResize(event: PointerEvent) {
  sidebarWidth.value = clampSidebarWidth(resizeStartWidth + event.clientX - resizeStartX);
}

function stopSidebarResize() {
  if (!resizingSidebar.value) return;

  resizingSidebar.value = false;
  window.removeEventListener('pointermove', handleSidebarResize);
  window.removeEventListener('pointerup', stopSidebarResize);
  window.removeEventListener('pointercancel', stopSidebarResize);
  document.body.style.cursor = previousBodyCursor;
  document.body.style.userSelect = previousBodyUserSelect;
}

function startSidebarResize(event: PointerEvent) {
  if (event.button !== 0) return;

  resizeStartX = event.clientX;
  resizeStartWidth = sidebarWidth.value;
  resizingSidebar.value = true;
  previousBodyCursor = document.body.style.cursor;
  previousBodyUserSelect = document.body.style.userSelect;
  document.body.style.cursor = 'col-resize';
  document.body.style.userSelect = 'none';
  window.addEventListener('pointermove', handleSidebarResize);
  window.addEventListener('pointerup', stopSidebarResize);
  window.addEventListener('pointercancel', stopSidebarResize);
  event.preventDefault();
}

function resizeSidebarBy(delta: number) {
  sidebarWidth.value = clampSidebarWidth(sidebarWidth.value + delta);
}

watchDebounced(
  [keyword, statusFilter, deptFilter],
  () => {
    checkedRowKeys.value = [];
    if (pagination.page !== 1) {
      pagination.page = 1;
    }
    void getData();
  },
  { debounce: 300, maxWait: 1000 }
);

onMounted(refreshAll);
onBeforeUnmount(stopSidebarResize);
</script>

<template>
  <div class="flex min-w-0 flex-1 flex-col gap-12px">
    <div class="card flex min-h-0 min-w-0 flex-1 overflow-hidden">
      <aside
        class="flex shrink-0 flex-col max-sm:hidden"
        :style="{ width: `${sidebarWidth}px` }"
      >
        <div
          class="flex shrink-0 items-center border-b border-line px-12px py-10px lg:h-42px lg:py-0"
        >
          <span class="text-14px font-medium">部门结构</span>
        </div>
        <div
          class="flex shrink-0 items-center border-b border-line px-12px py-8px lg:h-52px lg:py-0"
        >
          <NInput v-model:value="deptKeyword" size="small" clearable placeholder="搜索部门">
            <template #prefix><SvgIcon icon="mdi:magnify" /></template>
          </NInput>
        </div>
        <div class="min-h-0 flex-1 overflow-auto p-8px">
          <NTree
            v-model:expanded-keys="treeExpandedKeys"
            :data="treeOptions"
            :pattern="deptKeyword"
            :filter="filterDeptNode"
            :selected-keys="treeSelectedKeys"
            block-line
            selectable
            @update:selected-keys="handleTreeSelect"
          />
        </div>
      </aside>

      <div
        class="group relative w-8px shrink-0 touch-none cursor-col-resize outline-none max-sm:hidden"
        role="separator"
        aria-label="调整部门结构宽度"
        aria-orientation="vertical"
        :aria-valuemin="MIN_SIDEBAR_WIDTH"
        :aria-valuemax="MAX_SIDEBAR_WIDTH"
        :aria-valuenow="sidebarWidth"
        tabindex="0"
        @pointerdown="startSidebarResize"
        @keydown.left.prevent="resizeSidebarBy(-SIDEBAR_KEYBOARD_STEP)"
        @keydown.right.prevent="resizeSidebarBy(SIDEBAR_KEYBOARD_STEP)"
      >
        <span
          class="absolute inset-y-0 left-1/2 w-2px -translate-x-1/2 bg-line transition-colors group-hover:bg-primary group-focus-visible:bg-primary"
          :class="{ '!bg-primary': resizingSidebar }"
        />
      </div>

      <div class="flex min-h-0 min-w-0 flex-1 flex-col">
        <div class="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
          <div
            class="flex shrink-0 items-center border-b border-line px-16px py-12px max-sm:px-12px lg:h-42px lg:py-0"
          >
            <div class="w-full flex flex-wrap items-center justify-between gap-x-8px gap-y-8px">
              <h3 class="m-0 text-14px font-medium text-ink">用户列表</h3>
              <div class="flex flex-wrap items-center gap-6px">
                <NButton v-if="canAdd" type="primary" size="small" @click="openCreate">
                  <template #icon><SvgIcon icon="mdi:account-plus-outline" /></template>
                  新增
                </NButton>
                <NButton
                  v-if="canRemove"
                  size="small"
                  type="error"
                  quaternary
                  :disabled="!checkedRowKeys.length"
                  @click="removeSelected"
                >
                  <template #icon><SvgIcon icon="mdi:delete-outline" /></template>
                  删除
                </NButton>
              </div>
            </div>
          </div>
          <div
            class="flex shrink-0 items-center border-b border-line px-16px py-12px max-sm:px-12px lg:h-52px lg:py-0"
          >
            <div class="w-full flex flex-wrap items-center gap-x-16px gap-y-10px">
              <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
                <span class="shrink-0 text-12px text-muted whitespace-nowrap">用户信息</span>
                <NInput
                  v-model:value="keyword"
                  class="w-260px max-sm:min-w-0 max-sm:flex-1"
                  size="small"
                  clearable
                  placeholder="账号 / 姓名 / 手机号"
                />
              </div>
              <div class="flex min-w-0 items-center gap-8px max-sm:w-full">
                <span class="shrink-0 text-12px text-muted whitespace-nowrap">状态</span>
                <NSelect
                  v-model:value="statusFilter"
                  class="w-140px max-sm:min-w-0 max-sm:flex-1"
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
                  <div class="flex flex-col items-center gap-10px py-24px">
                    <SvgIcon
                      :icon="canReset ? 'mdi:filter-variant' : 'mdi:account-group-outline'"
                      class="text-28px text-muted"
                    />
                    <p class="m-0 text-13px text-muted">
                      {{ canReset ? '没有匹配当前筛选条件的用户' : '还没有用户' }}
                    </p>
                    <NButton v-if="canReset" size="small" secondary @click="handleReset">
                      清除筛选
                    </NButton>
                    <NButton v-else-if="canAdd" size="small" type="primary" @click="openCreate">
                      新增用户
                    </NButton>
                  </div>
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
      :is-self="editing ? isSelf(editing) : false"
      :is-protected-admin="editing ? isProtectedAdminUser(editing) : false"
      :role-options="roleOptions"
      :dept-options="deptOptions"
      :can-assign-roles="canAssignRoles"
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
