<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import type { FormInst, FormRules } from 'naive-ui';
import { createRole, updateRole } from '@/service/api';

defineOptions({
  name: 'RoleFormDialog'
});

const props = defineProps<{
  role?: Api.Role.Role | null;
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const formRef = ref<FormInst | null>(null);

const form = reactive({
  role_name: '',
  role_sort: 0 as number | null,
  status: '0' as '0' | '1',
  remark: ''
});

const rules: FormRules = {
  role_name: {
    validator: (_rule, value: string) =>
      value?.trim() ? true : new Error('角色名称不能为空'),
    trigger: ['blur', 'change']
  },
  role_sort: {
    type: 'number',
    required: true,
    message: '显示顺序不能为空',
    trigger: ['blur', 'change']
  }
};

const isEdit = computed(() => Boolean(props.role));
const isBuiltinAdmin = computed(() => props.role?.is_builtin && props.role.role_key === 'admin');

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    role_name: props.role?.role_name ?? '',
    role_sort: props.role?.role_sort ?? 0,
    status: props.role?.status ?? '0',
    remark: props.role?.remark ?? ''
  });
  void nextTick(() => formRef.value?.restoreValidation());
});

function payload() {
  return {
    role_name: form.role_name.trim(),
    role_sort: form.role_sort ?? 0,
    status: form.status,
    remark: form.remark.trim() || null
  };
}

async function persist() {
  submitting.value = true;
  try {
    const data = payload();
    const { error } = props.role ? await updateRole(props.role.id, data) : await createRole(data);
    if (error) return;

    window.$message?.success(props.role ? '角色已更新' : '角色已创建');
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
    content: `确认保存角色「${form.role_name.trim()}」的修改？`,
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
    :title="isEdit ? '编辑角色' : '新建角色'"
    style="width: min(640px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm ref="formRef" :model="form" :rules="rules" label-placement="top">
      <NFormItem label="角色名称" path="role_name" required>
        <NInput v-model:value="form.role_name" maxlength="64" show-count placeholder="例如：项目经理" />
      </NFormItem>
      <NFormItem label="显示顺序" path="role_sort" required>
        <NInputNumber v-model:value="form.role_sort" class="w-full" :min="0" :precision="0" />
      </NFormItem>
      <NFormItem label="角色状态" path="status">
        <NRadioGroup v-model:value="form.status" :disabled="isBuiltinAdmin">
          <NRadioButton value="0">正常</NRadioButton>
          <NRadioButton value="1">停用</NRadioButton>
        </NRadioGroup>
      </NFormItem>
      <NFormItem v-if="isEdit" label="权限字符">
        <NInput :value="role?.role_key ?? ''" class="font-mono" readonly />
      </NFormItem>
      <NFormItem v-if="isBuiltinAdmin">
        <p class="m-0 text-12px text-muted">超级管理员角色不能停用，权限字符由系统生成且不可修改。</p>
      </NFormItem>
      <NFormItem label="备注" path="remark">
        <NInput
          v-model:value="form.remark"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 4 }"
          maxlength="500"
          placeholder="补充角色职责、适用范围等信息"
          show-count
        />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '创建角色' }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>
