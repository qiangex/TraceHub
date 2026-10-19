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

const tableThemeOverrides = { borderColor: 'var(--th-line)' };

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

function toggleActive(user: Api.User.User) {
  const nextActive = !user.is_active;

  window.$dialog?.warning({
    title: nextActive ? '启用账号' : '停用账号',
    content: nextActive
      ? `确认启用成员「${user.display_name}」？启用后该账号可以重新登录。`
      : `确认停用成员「${user.display_name}」？停用后该账号将无法登录，历史记录会保留。`,
    positiveText: nextActive ? '确认启用' : '确认停用',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await updateUser(user.id, { is_active: nextActive });

      if (error) return;

      window.$message?.success(nextActive ? '已启用' : '已停用');
      await metaStore.load(true);
      await load();
    }
  });
}

function rowKey(row: Api.User.User) {
  return row.id;
}

/** 当前登录账号：停用自己会把所有人锁在门外，按钮直接不给点（后端也会拦） */
function isSelf(row: Api.User.User) {
  return String(row.id) === authStore.userInfo.userId;
}

const columns: NaiveUI.TableColumn<Api.User.User>[] = [
  {
    title: '序号',
    key: 'index',
    width: 64,
    align: 'center',
    titleAlign: 'center',
    fixed: 'left',
    render: (_row, index) => index + 1
  },
  { title: '账号', key: 'username', minWidth: 140, align: 'left', titleAlign: 'center' },
  { title: '姓名', key: 'display_name', minWidth: 120, align: 'center', titleAlign: 'center' },
  {
    title: '角色',
    key: 'role',
    width: 110,
    align: 'center',
    titleAlign: 'center',
    render: row => labelOf(USER_ROLES, row.role)
  },
  { title: '邮箱', key: 'email', minWidth: 180, align: 'left', titleAlign: 'center', render: row => row.email ?? '-' },
  {
    title: '状态',
    key: 'is_active',
    width: 100,
    align: 'center',
    titleAlign: 'center',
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
          align: 'center' as const,
          titleAlign: 'center' as const,
          fixed: 'right' as const,
          render: (row: Api.User.User) =>
            h('div', { class: 'flex justify-center gap-4px' }, [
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
      <NDataTable
        size="small"
        :bordered="false"
        :single-line="false"
        :columns="columns"
        :data="users"
        :loading="loading"
        :row-key="rowKey"
        :scroll-x="900"
        :theme-overrides="tableThemeOverrides"
      />
    </div>

    <UserFormDialog v-model:visible="formVisible" :user="editing" @saved="handleSaved" />
  </div>
</template>

<style scoped></style>
