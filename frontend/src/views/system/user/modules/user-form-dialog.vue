<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { FormInst, FormRules, TreeSelectOption } from 'naive-ui';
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
const formRef = ref<FormInst | null>(null);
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

const rules = computed<FormRules>(() => ({
  username: [
    { required: true, message: '账号不能为空', trigger: ['input', 'blur'] },
    { min: 2, max: 64, message: '账号长度必须介于 2 和 64 之间', trigger: ['input', 'blur'] }
  ],
  display_name: [{ required: true, message: '姓名不能为空', trigger: ['input', 'blur'] }],
  password: isEdit.value
    ? []
    : [
        { required: true, message: '初始密码不能为空', trigger: ['input', 'blur'] },
        { min: 6, max: 128, message: '密码长度必须至少 6 位', trigger: ['input', 'blur'] },
        {
          pattern: /^[^<>"'|\\]+$/,
          message: '不能包含非法字符：< > " \' \\ |',
          trigger: ['input', 'blur']
        }
      ],
  email: [{ type: 'email', message: '请输入正确的邮箱地址', trigger: ['blur', 'change'] }],
  phone_number: [
    { pattern: /^1[3456789][0-9]\d{8}$/, message: '请输入正确的手机号码', trigger: ['input', 'blur'] }
  ],
  role_ids: [{ type: 'array', required: true, message: '请至少选择一个角色', trigger: ['change', 'blur'] }]
}));

const roleSelectOptions = computed(() =>
  props.roleOptions.map(role => ({ label: role.role_name, value: role.id }))
);

const deptSelectOptions = computed(() => toDeptOptions(props.deptOptions));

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
  formRef.value?.restoreValidation();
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
  const { error } = props.user
    ? await updateUser(props.user.id, {
        ...payload(),
        ...(form.password ? { password: form.password } : {})
      })
    : await createUser({
        username: form.username.trim(),
        password: form.password,
        ...payload()
      });

  if (error) return;

  window.$message?.success(props.user ? '已保存' : '已创建');
  emit('saved');
  visible.value = false;
}

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false);
  if (!valid) return;

  submitting.value = true;
  try {
    if (!isEdit.value) {
      await save();
      return;
    }

    window.$dialog?.warning({
      title: '确认保存修改',
      content: `确认保存用户「${form.display_name}」的修改？`,
      positiveText: '确认保存',
      negativeText: '取消',
      onPositiveClick: save
    });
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
    :title="isEdit ? '编辑用户' : '新建用户'"
    style="width: min(620px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm ref="formRef" :model="form" :rules="rules" label-placement="top">
      <div class="grid gap-x-12px sm:grid-cols-2">
        <NFormItem label="账号" path="username" required>
          <NInput v-model:value="form.username" :disabled="isEdit" placeholder="登录账号" />
        </NFormItem>
        <NFormItem label="姓名" path="display_name" required>
          <NInput v-model:value="form.display_name" placeholder="显示姓名" />
        </NFormItem>
        <NFormItem :label="isEdit ? '重置密码' : '初始密码'" path="password" :required="!isEdit">
          <NInput
            v-model:value="form.password"
            type="password"
            show-password-on="click"
            :placeholder="isEdit ? '留空表示不改' : '至少 6 位'"
          />
        </NFormItem>
        <NFormItem label="部门" path="dept_id">
          <NTreeSelect
            v-model:value="form.dept_id"
            :options="deptSelectOptions"
            clearable
            placeholder="选择部门"
          />
        </NFormItem>
        <NFormItem label="角色" path="role_ids" required>
          <NSelect v-model:value="form.role_ids" :options="roleSelectOptions" multiple placeholder="选择角色" />
        </NFormItem>
        <NFormItem label="岗位" path="job_title">
          <NInput v-model:value="form.job_title" placeholder="例如：项目经理" />
        </NFormItem>
        <NFormItem label="手机号" path="phone_number">
          <NInput v-model:value="form.phone_number" placeholder="选填" />
        </NFormItem>
        <NFormItem label="邮箱" path="email">
          <NInput v-model:value="form.email" placeholder="选填" />
        </NFormItem>
        <NFormItem label="状态" path="is_active">
          <NSwitch v-model:value="form.is_active">
            <template #checked>启用</template>
            <template #unchecked>停用</template>
          </NSwitch>
        </NFormItem>
      </div>
      <NFormItem label="备注" path="remark">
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
