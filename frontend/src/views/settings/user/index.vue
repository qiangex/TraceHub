<script setup lang="ts">
import { h, onMounted, reactive, ref } from 'vue';
import { NButton } from 'naive-ui';
import { useLoading } from '@sa/hooks';
import { USER_ROLES, labelOf } from '@/constants/business';
import { createUser, fetchUsers, updateUser } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';

/** 成员管理：成员负责记录，只有管理员能新增和停用账号。 */
const authStore = useAuthStore();
const metaStore = useMetaStore();
const { loading, startLoading, endLoading } = useLoading();

const users = ref<Api.User.User[]>([]);
const form = reactive<Api.User.CreatePayload>({
  username: '',
  display_name: '',
  password: '',
  role: 'member',
  email: ''
});

const roleOptions = USER_ROLES.map(entry => ({ label: entry.label, value: entry.value }));

async function load() {
  startLoading();
  try {
    const { data } = await fetchUsers();
    users.value = data ?? [];
  } finally {
    endLoading();
  }
}

async function create() {
  if (!form.username || !form.display_name || !form.password) {
    window.$message?.warning('账号、姓名、密码都需要填写');
    return;
  }

  const { error } = await createUser({ ...form, email: form.email || undefined });

  if (error) return;

  window.$message?.success('已创建');
  Object.assign(form, { username: '', display_name: '', password: '', role: 'member', email: '' });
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
          width: 90,
          align: 'right' as const,
          render: (row: Api.User.User) =>
            h(
              NButton,
              { size: 'small', quaternary: true, onClick: () => toggleActive(row) },
              { default: () => (row.is_active ? '停用' : '启用') }
            )
        }
      ]
    : [])
];

onMounted(load);
</script>

<template>
  <div class="flex flex-col">
    <PageHeader title="成员管理" subtitle="成员负责记录，管理员可以维护账号" />

    <div class="card-pad">
      <div v-if="authStore.isAdmin" class="mb-16px flex flex-wrap items-center gap-10px">
        <NInput v-model:value="form.username" class="w-140px" placeholder="账号" />
        <NInput v-model:value="form.display_name" class="w-140px" placeholder="姓名" />
        <NInput v-model:value="form.password" class="w-140px" type="password" placeholder="初始密码" />
        <NSelect v-model:value="form.role" class="w-120px" :options="roleOptions" />
        <NButton type="primary" @click="create">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新增成员
        </NButton>
      </div>
      <p v-else class="mt-0 mb-16px text-13px text-muted">只有管理员可以新增成员</p>

      <NDataTable size="small" :columns="columns" :data="users" :loading="loading" :row-key="rowKey" />
    </div>
  </div>
</template>

<style scoped></style>
