<script setup lang="ts">
import { h, onMounted, ref } from 'vue';
import { NButton } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { USER_ROLES, labelOf } from '@/constants/business';
import { fetchUsers, updateUser } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';
import UserFormDialog from './modules/user-form-dialog.vue';

/** 成员管理：成员负责记录，只有管理员能新增、编辑和停用账号。 */
const authStore = useAuthStore();
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const users = ref<Api.User.User[]>([]);
const formVisible = ref(false);
const editing = ref<Api.User.User | null>(null);

async function load() {
  startLoading();
  try {
    const { data } = await fetchUsers();
    users.value = data ?? [];
  } finally {
    endLoading();
  }
}

function openCreate() {
  editing.value = null;
  formVisible.value = true;
}

function openEdit(user: Api.User.User) {
  editing.value = user;
  formVisible.value = true;
}

/** 成员改完，下拉选项和列表都得跟着更新 */
async function handleSaved() {
  await metaStore.load(true);
  await load();
}

async function toggleActive(user: Api.User.User) {
  const { error } = await updateUser(user.id, { is_active: !user.is_active });

  if (error) return;

  window.$message?.success(user.is_active ? '已停用' : '已启用');
  await metaStore.load(true);
  await load();
}

function rowKey(row: Api.User.User) {
  return row.id;
}

/** 当前登录账号：停用自己会把所有人锁在门外，按钮直接不给点（后端也会拦） */
function isSelf(row: Api.User.User) {
  return String(row.id) === authStore.userInfo.userId;
}

const columns: NaiveUI.TableColumn<Api.User.User>[] = [
  { title: '账号', key: 'username', minWidth: 140 },
  { title: '姓名', key: 'display_name', minWidth: 120 },
  { title: '角色', key: 'role', width: 110, render: row => labelOf(USER_ROLES, row.role) },
  { title: '邮箱', key: 'email', minWidth: 180, render: row => row.email ?? '-' },
  {
    title: '状态',
    key: 'is_active',
    width: 100,
    render: row =>
      h(
        'span',
        {
          class: `rd px-8px text-12px leading-19px ${row.is_active ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'}`
        },
        row.is_active ? '启用' : '停用'
      )
  },
  ...(authStore.isAdmin
    ? [
        {
          title: '操作',
          key: 'actions',
          width: 130,
          align: 'right' as const,
          render: (row: Api.User.User) =>
            h('div', { class: 'flex justify-end gap-4px' }, [
              h(
                NButton,
                { size: 'small', quaternary: true, title: '编辑', onClick: () => openEdit(row) },
                { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
              ),
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  disabled: isSelf(row),
                  title: isSelf(row) ? '不能停用当前登录的账号' : row.is_active ? '停用' : '启用',
                  onClick: () => toggleActive(row)
                },
                { default: () => (row.is_active ? '停用' : '启用') }
              )
            ])
        }
      ]
    : [])
];

onMounted(load);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader>
      <template #actions>
        <NButton v-if="authStore.isAdmin" type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新增成员
        </NButton>
      </template>
    </PageHeader>

    <div class="card overflow-hidden">
      <NDataTable size="small" :bordered="false" :columns="columns" :data="users" :loading="loading" :row-key="rowKey" />
    </div>

    <UserFormDialog v-model:visible="formVisible" :user="editing" @saved="handleSaved" />
  </div>
</template>

<style scoped></style>
