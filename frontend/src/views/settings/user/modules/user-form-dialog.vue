<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeSelectOption } from 'naive-ui';
import { createUser, updateUser } from '@/service/api';

defineOptions({
  name: 'UserFormDialog'
});

const props = defineProps<{
  user?: Api.User.User | null;
  roleOptions: Api.Role.Brief[];
  deptOptions: Api.Dept.Brief[];
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);

const form = reactive({
  username: '',
  display_name: '',
  password: '',
  email: '',
  phone_number: '',
  job_title: '',
  role_ids: [] as number[],
  dept_id: null as number | null,
  remark: '',
  is_active: true
});

const isEdit = computed(() => Boolean(props.user));

const roleSelectOptions = computed(() =>
  props.roleOptions.map(role => ({ label: role.role_name, value: role.id }))
);

const deptSelectOptions = computed(() =>
  toDeptOptions(props.deptOptions)
);

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    username: props.user?.username ?? '',
    display_name: props.user?.display_name ?? '',
    password: '',
    email: props.user?.email ?? '',
    phone_number: props.user?.phone_number ?? '',
    job_title: props.user?.job_title ?? '',
    role_ids: props.user?.roles.map(role => role.id) ?? [],
    dept_id: props.user?.dept_id ?? null,
    remark: props.user?.remark ?? '',
    is_active: props.user?.is_active ?? true
  });
});

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => ({
    label: node.dept_name,
    key: node.id,
    children: toDeptOptions(node.children)
  }));
}

function payload() {
  return {
    display_name: form.display_name.trim(),
    email: form.email.trim() || null,
    phone_number: form.phone_number.trim() || null,
    job_title: form.job_title.trim() || null,
    dept_id: form.dept_id,
    role_ids: form.role_ids,
    remark: form.remark.trim() || null,
    is_active: form.is_active
  };
}

async function save() {
  const displayName = form.display_name.trim();
  if (!displayName) {
    window.$message?.warning('姓名不能为空');
    return;
  }
  if (!isEdit.value && (!form.username.trim() || !form.password)) {
    window.$message?.warning('账号和初始密码都需要填写');
    return;
  }
  if (!form.role_ids.length) {
    window.$message?.warning('请至少选择一个角色');
    return;
  }

  submitting.value = true;
  try {
    const data = payload();
    const { error } = props.user
      ? await updateUser(props.user.id, {
          ...data,
          ...(form.password ? { password: form.password } : {})
        })
      : await createUser({
          username: form.username.trim(),
          password: form.password,
          ...data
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
  if (!isEdit.value) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存用户「${form.display_name}」的修改？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: save
  });
}
</script>

<template>
  <NModal
    v-model:show="visible"
    preset="card"
    content-scrollable
    :title="isEdit ? '编辑用户' : '新建用户'"
    style="width: min(620px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="top">
      <div class="grid gap-x-12px sm:grid-cols-2">
        <NFormItem label="账号" required>
          <NInput v-model:value="form.username" :disabled="isEdit" placeholder="登录账号" />
        </NFormItem>
        <NFormItem label="姓名" required>
          <NInput v-model:value="form.display_name" placeholder="显示姓名" />
        </NFormItem>
        <NFormItem :label="isEdit ? '重置密码' : '初始密码'" :required="!isEdit">
          <NInput
            v-model:value="form.password"
            type="password"
            :placeholder="isEdit ? '留空表示不改' : '至少 6 位'"
          />
        </NFormItem>
        <NFormItem label="部门">
          <NTreeSelect
            v-model:value="form.dept_id"
            :options="deptSelectOptions"
            clearable
            placeholder="选择部门"
          />
        </NFormItem>
        <NFormItem label="角色" required>
          <NSelect v-model:value="form.role_ids" :options="roleSelectOptions" multiple placeholder="选择角色" />
        </NFormItem>
        <NFormItem label="岗位">
          <NInput v-model:value="form.job_title" placeholder="例如：项目经理" />
        </NFormItem>
        <NFormItem label="手机号">
          <NInput v-model:value="form.phone_number" placeholder="选填" />
        </NFormItem>
        <NFormItem label="邮箱">
          <NInput v-model:value="form.email" placeholder="选填" />
        </NFormItem>
        <NFormItem label="状态">
          <NSwitch v-model:value="form.is_active">
            <template #checked>启用</template>
            <template #unchecked>停用</template>
          </NSwitch>
        </NFormItem>
      </div>
      <NFormItem label="备注">
        <NInput v-model:value="form.remark" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" maxlength="500" />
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
