<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { useLoading } from '@sa/hooks';
import { fetchUsers, updateUser } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { createUserColumns } from './modules/table-columns';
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

const columns = createUserColumns({
  isAdmin: authStore.isAdmin,
  isSelf,
  onEdit: openEdit,
  onToggleActive: toggleActive
});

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
