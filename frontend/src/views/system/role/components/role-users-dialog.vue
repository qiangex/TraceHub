<script setup lang="ts">
import { computed, h, ref, watch } from 'vue';
import { NTag } from 'naive-ui';
import { isProtectedAdminRole, isProtectedAdminUser } from '@/constants/rbac';
import { fetchRoleUserOptions, fetchRoleUsers, updateRoleUsers } from '@/service/api';

defineOptions({
  name: 'RoleUsersDialog'
});

const props = defineProps<{
  role: Api.Role.ListItem | null;
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const loading = ref(false);
const loaded = ref(false);
const submitting = ref(false);
const keyword = ref('');
const users = ref<Api.User.Detail[]>([]);
const checkedRowKeys = ref<Array<string | number>>([]);
let loadRequestId = 0;

const filteredUsers = computed(() => {
  const query = keyword.value.trim().toLocaleLowerCase('zh-CN');
  if (!query) return users.value;

  return users.value.filter(user =>
    [user.username, user.display_name, user.dept_name, user.phone_number]
      .filter(Boolean)
      .some(value => String(value).toLocaleLowerCase('zh-CN').includes(query))
  );
});

const columns: NaiveUI.TableColumn<Api.User.Detail>[] = [
  {
    type: 'selection',
    width: 44,
    fixed: 'left',
    disabled: row => isProtectedAdminRole(props.role?.role_key) && isProtectedAdminUser(row)
  },
  {
    title: '用户名称',
    key: 'username',
    minWidth: 130,
    align: 'left',
    titleAlign: 'center',
    render: row => row.username
  },
  {
    title: '用户昵称',
    key: 'display_name',
    minWidth: 120,
    align: 'center',
    titleAlign: 'center',
    render: row => row.display_name || '-'
  },
  {
    title: '部门',
    key: 'dept_name',
    minWidth: 140,
    align: 'center',
    titleAlign: 'center',
    render: row => row.dept_name || '-'
  },
  {
    title: '手机号码',
    key: 'phone_number',
    minWidth: 130,
    align: 'center',
    titleAlign: 'center',
    render: row => row.phone_number || '-'
  },
  {
    title: '状态',
    key: 'is_active',
    width: 90,
    align: 'center',
    titleAlign: 'center',
    render: row =>
      h(
        NTag,
        { size: 'small', bordered: false, type: row.is_active ? 'success' : 'error' },
        { default: () => (row.is_active ? '启用' : '停用') }
      )
  }
];
const tableScrollX = computed(() =>
  columns.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

watch(visible, async open => {
  const requestId = ++loadRequestId;
  if (!open || !props.role) {
    loading.value = false;
    loaded.value = false;
    return;
  }

  keyword.value = '';
  users.value = [];
  checkedRowKeys.value = [];
  loaded.value = false;
  loading.value = true;
  const roleId = props.role.id;
  try {
    const [{ data: assigned }, { data: allUsers }] = await Promise.all([
      fetchRoleUsers(roleId),
      fetchRoleUserOptions(roleId)
    ]);
    if (!assigned || !allUsers || requestId !== loadRequestId || !visible.value || props.role?.id !== roleId) {
      return;
    }
    users.value = allUsers ?? [];
    checkedRowKeys.value = assigned.map(user => user.id);
    loaded.value = true;
  } finally {
    if (requestId === loadRequestId) {
      loading.value = false;
    }
  }
});

function rowKey(row: Api.User.Detail) {
  return row.id;
}

async function save() {
  if (!props.role || loading.value || !loaded.value) return;

  submitting.value = true;
  try {
    const { error } = await updateRoleUsers(props.role.id, {
      user_ids: checkedRowKeys.value.map(Number)
    });
    if (error) return;

    window.$message?.success('角色用户已更新');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :auto-focus="false"
    :close-on-esc="!submitting"
    :mask-closable="!submitting"
    :title="`分配用户 - ${role?.role_name ?? ''}`"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <div class="mb-10px flex flex-wrap items-center justify-between gap-8px">
      <NInput
        v-model:value="keyword"
        class="w-260px max-sm:w-full"
        size="small"
        clearable
        placeholder="搜索用户名称、昵称、部门或手机"
      />
      <span class="text-12px text-muted">已分配 {{ checkedRowKeys.length }} 人</span>
    </div>
    <div class="overflow-hidden rd-10px border border-line">
      <NDataTable
        v-model:checked-row-keys="checkedRowKeys"
        size="small"
        :bordered="false"
        :columns="columns"
        :data="filteredUsers"
        :loading="loading"
        :max-height="360"
        :row-key="rowKey"
        :scroll-x="tableScrollX"
        :single-line="false"
      >
        <template #empty>
          <p class="m-0 py-16px text-center text-12px text-muted">没有匹配的用户</p>
        </template>
      </NDataTable>
    </div>
    <p class="mb-0 mt-10px text-12px text-muted">勾选用户后保存；取消勾选会移除该角色，不会删除用户账号。</p>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" :disabled="loading || !loaded" @click="save">保存分配</NButton>
      </div>
    </template>
  </NModal>
</template>
