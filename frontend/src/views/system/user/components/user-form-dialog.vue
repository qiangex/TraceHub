<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import type { FormInst, FormRules, TreeSelectOption } from 'naive-ui';
import { createUser, updateUser } from '@/service/api';
import { isProtectedAdminRole } from '@/constants/rbac';

defineOptions({
  name: 'UserFormDialog'
});

const props = defineProps<{
  user?: Api.User.Detail | null;
  isSelf?: boolean;
  isProtectedAdmin?: boolean;
  roleOptions: Api.Role.Brief[];
  deptOptions: Api.Dept.Brief[];
  canAssignRoles: boolean;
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
  email: [
    {
      validator: (_rule, value: string) => {
        const email = (value ?? '').trim();
        return !email || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || new Error('请输入正确的邮箱地址');
      },
      trigger: ['input', 'blur']
    }
  ],
  phone_number: [
    {
      validator: (_rule, value: string) => {
        const phone = (value ?? '').trim();
        return !phone || /^1[3-9]\d{9}$/.test(phone) || new Error('请输入正确的手机号码');
      },
      trigger: ['input', 'blur']
    }
  ]
}));

const roleSelectOptions = computed(() =>
  props.roleOptions.map(role => ({
    label: role.status === '0' ? role.role_name : `${role.role_name}（已停用）`,
    value: role.id,
    disabled: Boolean(props.isProtectedAdmin && isProtectedAdminRole(role.role_key))
  }))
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
  void nextTick(() => formRef.value?.restoreValidation());
});

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => {
    const children = toDeptOptions(node.children);
    return {
      label: node.dept_name,
      key: node.id,
      disabled: node.status === '1' && node.id !== form.dept_id,
      ...(children.length ? { children } : {})
    };
  });
}

function payload() {
  const roleIds = new Set(form.role_ids);
  if (props.isProtectedAdmin) {
    props.user?.roles
      .filter(role => isProtectedAdminRole(role.role_key))
      .forEach(role => roleIds.add(role.id));
  }

  return {
    display_name: form.display_name.trim(),
    email: form.email.trim() || null,
    phone_number: form.phone_number.trim() || null,
    job_title: form.job_title.trim() || null,
    dept_id: form.dept_id,
    remark: form.remark.trim() || null,
    is_active: form.is_active,
    ...(props.canAssignRoles ? { role_ids: [...roleIds] } : {})
  };
}

async function persist() {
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

async function submit() {
  const valid = await formRef.value?.validate().catch(() => false);
  if (!valid) return;

  if (!isEdit.value) {
    await persist();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存用户「${form.display_name.trim()}」的修改？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: persist
  });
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
    :title="isEdit ? '编辑用户' : '新建用户'"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm
      ref="formRef"
      :model="form"
      :rules="rules"
      label-placement="left"
      label-align="right"
      label-width="88"
    >
      <div class="mb-10px">
        <h4 class="m-0 text-13px font-600 text-ink">账号信息</h4>
        <p class="m-0 mt-2px text-12px text-muted">账号创建后不可修改，其他资料可随时维护。</p>
      </div>
      <div class="grid gap-x-14px sm:grid-cols-2">
        <NFormItem label="账号" path="username" required>
          <NInput
            v-model:value="form.username"
            :disabled="isEdit"
            maxlength="64"
            show-count
            placeholder="登录账号"
          />
        </NFormItem>
        <NFormItem label="姓名" path="display_name" required>
          <NInput
            v-model:value="form.display_name"
            maxlength="64"
            show-count
            placeholder="显示姓名"
          />
        </NFormItem>
        <NFormItem :label="isEdit ? '重置密码' : '初始密码'" path="password" :required="!isEdit">
          <NInput
            v-model:value="form.password"
            type="password"
            show-password-on="click"
            maxlength="128"
            :placeholder="isEdit ? '留空表示不改' : '至少 6 位'"
          />
        </NFormItem>
        <NFormItem label="手机号码" path="phone_number">
          <NInput v-model:value="form.phone_number" maxlength="32" placeholder="选填" />
        </NFormItem>
        <NFormItem label="邮箱" path="email">
          <NInput v-model:value="form.email" maxlength="255" placeholder="选填" />
        </NFormItem>
        <NFormItem label="岗位" path="job_title">
          <NInput
            v-model:value="form.job_title"
            maxlength="64"
            placeholder="例如：项目经理"
          />
        </NFormItem>
      </div>

      <div class="mb-10px mt-2px border-t border-line pt-14px">
        <h4 class="m-0 text-13px font-600 text-ink">组织与权限</h4>
        <p class="m-0 mt-2px text-12px text-muted">部门用于筛选和报表归属，角色决定账号可访问的功能。</p>
      </div>
      <div class="grid gap-x-14px sm:grid-cols-2">
        <NFormItem label="部门" path="dept_id">
          <NTreeSelect
            v-model:value="form.dept_id"
            :options="deptSelectOptions"
            clearable
            filterable
            placeholder="选择部门"
          />
        </NFormItem>
        <NFormItem label="状态" path="is_active">
          <NSwitch v-model:value="form.is_active" :disabled="isSelf || isProtectedAdmin">
            <template #checked>启用</template>
            <template #unchecked>停用</template>
          </NSwitch>
          <span v-if="isSelf" class="ml-8px text-12px text-muted">当前登录账号不能停用</span>
          <span v-else-if="isProtectedAdmin" class="ml-8px text-12px text-muted">
            系统管理员账号不能停用
          </span>
        </NFormItem>
        <NFormItem v-if="canAssignRoles" class="sm:col-span-2" label="角色" path="role_ids">
          <NSelect
            v-model:value="form.role_ids"
            :options="roleSelectOptions"
            multiple
            filterable
            placeholder="选择角色"
          />
          <span v-if="isProtectedAdmin" class="mt-6px text-12px text-muted">
            系统管理员角色不可移除，其他角色可调整
          </span>
        </NFormItem>
      </div>

      <NFormItem label="备注" path="remark">
        <NInput
          v-model:value="form.remark"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 4 }"
          maxlength="500"
          show-count
          placeholder="补充职责、协作方式等信息"
        />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '创建用户' }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>
