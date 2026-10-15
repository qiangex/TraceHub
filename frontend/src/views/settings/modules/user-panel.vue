<script setup lang="ts">
import { NButton, NDataTable, NInput, NSelect } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { Plus } from 'lucide-vue-next'
import { h, onMounted, reactive, ref } from 'vue'

import { useLoading } from '@/hooks/common/use-loading'
import { createUser, fetchUsers, updateUser } from '@/service/api'
import { useAuthStore } from '@/store/modules/auth'
import { useMetaStore } from '@/store/modules/meta'
import type { User, UserCreatePayload } from '@/typings/api'
import { message } from '@/utils/feedback'

const ROLE_LABELS: Record<string, string> = { admin: '管理员', member: '成员', viewer: '只读' }
const roleOptions = Object.entries(ROLE_LABELS).map(([value, label]) => ({ label, value }))

const authStore = useAuthStore()
const metaStore = useMetaStore()
const { loading, withLoading } = useLoading()

const users = ref<User[]>([])
const form = reactive<UserCreatePayload>({
  username: '',
  display_name: '',
  password: '',
  role: 'member',
  email: '',
})

async function load() {
  await withLoading(async () => {
    users.value = await fetchUsers()
  })
}

async function create() {
  if (!form.username || !form.display_name || !form.password) {
    message()?.warning('账号、姓名、密码都需要填写')
    return
  }

  await createUser({ ...form, email: form.email || undefined })
  message()?.success('已创建')
  Object.assign(form, { username: '', display_name: '', password: '', role: 'member', email: '' })
  await metaStore.load(true)
  await load()
}

async function toggleActive(user: User) {
  await updateUser(user.id, { is_active: !user.is_active })
  message()?.success(user.is_active ? '已停用' : '已启用')
  await metaStore.load(true)
  await load()
}

const columns: DataTableColumns<User> = [
  { title: '账号', key: 'username', minWidth: 140 },
  { title: '姓名', key: 'display_name', minWidth: 120 },
  { title: '角色', key: 'role', width: 110, render: (row) => ROLE_LABELS[row.role] ?? row.role },
  { title: '邮箱', key: 'email', minWidth: 180, render: (row) => row.email ?? '-' },
  {
    title: '状态',
    key: 'is_active',
    width: 100,
    render: (row) =>
      h(
        'span',
        {
          class: `rounded px-2 text-xs leading-[19px] ${row.is_active ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'}`,
        },
        row.is_active ? '启用' : '停用',
      ),
  },
  ...(authStore.isAdmin
    ? [
        {
          title: '',
          key: 'actions',
          width: 90,
          align: 'right' as const,
          render: (row: User) =>
            h(
              NButton,
              { size: 'small', quaternary: true, onClick: () => toggleActive(row) },
              { default: () => (row.is_active ? '停用' : '启用') },
            ),
        },
      ]
    : []),
]

onMounted(load)
</script>

<template>
  <div class="card-pad">
    <div v-if="authStore.isAdmin" class="mb-4 flex flex-wrap items-center gap-2.5">
      <NInput v-model:value="form.username" style="width: 140px" placeholder="账号" />
      <NInput v-model:value="form.display_name" style="width: 140px" placeholder="姓名" />
      <NInput v-model:value="form.password" style="width: 140px" type="password" placeholder="初始密码" />
      <NSelect v-model:value="form.role" style="width: 120px" :options="roleOptions" />
      <NButton type="primary" @click="create">
        <template #icon><Plus :size="15" /></template>
        新增成员
      </NButton>
    </div>
    <p v-else class="mt-0 mb-4 text-[13px] text-muted">只有管理员可以新增成员</p>

    <NDataTable size="small" :columns="columns" :data="users" :loading="loading" :row-key="(row: User) => row.id" />
  </div>
</template>
