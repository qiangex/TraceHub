<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { USER_ROLES } from '@/constants/business';
import { createUser, updateUser } from '@/service/api';

defineOptions({
  name: 'UserFormDialog'
});

/**
 * 成员新增 / 编辑表单。
 *
 * 新增成员要填四五个字段，摊在页面上会把列表挤下去，所以收进弹窗；
 * 编辑时账号不可改（它是登录名），密码留空表示不动。
 */
const props = defineProps<{ user?: Api.User.User | null }>();

const emit = defineEmits<{ saved: [] }>();

const visible = defineModel<boolean>('visible', { required: true });

const submitting = ref(false);

const form = reactive({
  username: '',
  display_name: '',
  password: '',
  role: 'member' as Api.User.Role,
  email: ''
});

const roleOptions = USER_ROLES.map(entry => ({ label: entry.label, value: entry.value }));

const isEdit = computed(() => Boolean(props.user));

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    username: props.user?.username ?? '',
    display_name: props.user?.display_name ?? '',
    password: '',
    role: props.user?.role ?? 'member',
    email: props.user?.email ?? ''
  });
});

async function save() {
  submitting.value = true;
  try {
    const { error } = props.user
      ? await updateUser(props.user.id, {
          display_name: form.display_name,
          role: form.role,
          email: form.email || null,
          ...(form.password ? { password: form.password } : {})
        })
      : await createUser({
          username: form.username,
          display_name: form.display_name,
          password: form.password,
          role: form.role,
          email: form.email || undefined
        });

    if (error) return;

    window.$message?.success(props.user ? '已保存' : '已创建');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!isEdit.value && (!form.username || !form.display_name || !form.password)) {
    window.$message?.warning('账号、姓名、密码都需要填写');
    return;
  }

  if (isEdit.value && !form.display_name) {
    window.$message?.warning('姓名不能为空');
    return;
  }

  if (!props.user) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存成员「${form.display_name}」的修改？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: async () => {
      await save();
    }
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="isEdit ? '编辑成员' : '新增成员'"
    style="width: min(460px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="84">
      <NFormItem label="账号" required>
        <NInput v-model:value="form.username" :disabled="isEdit" placeholder="登录用的账号" />
      </NFormItem>
      <NFormItem label="姓名" required>
        <NInput v-model:value="form.display_name" placeholder="显示名" />
      </NFormItem>
      <NFormItem :label="isEdit ? '重置密码' : '初始密码'" :required="!isEdit">
        <NInput v-model:value="form.password" type="password" :placeholder="isEdit ? '留空表示不改' : '至少 6 位'" />
      </NFormItem>
      <NFormItem label="角色">
        <NSelect v-model:value="form.role" :options="roleOptions" />
      </NFormItem>
      <NFormItem label="邮箱">
        <NInput v-model:value="form.email" placeholder="选填" />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>

<style scoped></style>
