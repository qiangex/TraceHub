<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue';
import type { FormInst, FormRules, TreeSelectOption } from 'naive-ui';
import { createDept, updateDept } from '@/service/api';

defineOptions({
  name: 'DeptFormDialog'
});

const props = defineProps<{
  dept?: Api.Dept.Node | null;
  defaultParentId?: number | null;
  deptOptions: Api.Dept.Brief[];
  userOptions: Api.User.Brief[];
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const formRef = ref<FormInst | null>(null);

const form = reactive({
  parent_id: null as number | null,
  dept_name: '',
  order_num: 0 as number | null,
  leader_id: null as number | null,
  phone_number: '',
  status: '0' as '0' | '1',
  remark: ''
});

const rules: FormRules = {
  dept_name: [
    { required: true, message: '部门名称不能为空', trigger: ['blur', 'change'] },
    {
      validator: (_rule, value: string) =>
        value?.trim() ? true : new Error('部门名称不能为空'),
      trigger: ['blur', 'change']
    }
  ],
  order_num: { type: 'number', required: true, message: '显示顺序不能为空', trigger: ['blur', 'change'] },
  phone_number: [
    {
      validator: (_rule, value: string) => {
        const phone = value.trim();
        return !phone || /^[0-9+\-() ]{6,32}$/.test(phone) || new Error('请输入有效的联系电话');
      },
      trigger: ['blur', 'input']
    }
  ]
};

const isEdit = computed(() => Boolean(props.dept));
const isRootDept = computed(() => isEdit.value && props.dept?.parent_id === null);

/** 编辑时排除当前部门及其子树，避免把部门挂到自己下面。 */
const excludedIds = computed(() => {
  if (!props.dept) return new Set<number>();
  const ids = new Set<number>();
  const walk = (nodes: Api.Dept.Node[]) => {
    nodes.forEach(node => {
      ids.add(node.id);
      walk(node.children ?? []);
    });
  };
  walk([props.dept]);
  return ids;
});

const deptSelectOptions = computed(() => {
  const prune = (nodes: Api.Dept.Brief[]): Api.Dept.Brief[] =>
    nodes
      .filter(node => !excludedIds.value.has(node.id))
      .map(node => ({ ...node, children: prune(node.children ?? []) }));

  return toDeptOptions(prune(props.deptOptions));
});

const leaderOptions = computed(() =>
  props.userOptions.map(user => ({ label: `${user.display_name}（${user.username}）`, value: user.id }))
);

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    parent_id: props.dept?.parent_id ?? props.defaultParentId ?? null,
    dept_name: props.dept?.dept_name ?? '',
    order_num: props.dept?.order_num ?? 0,
    leader_id: props.dept?.leader_id ?? null,
    phone_number: props.dept?.phone_number ?? '',
    status: props.dept?.status ?? '0',
    remark: props.dept?.remark ?? ''
  });
  void nextTick(() => formRef.value?.restoreValidation());
});

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => {
    const children = toDeptOptions(node.children ?? []);
    return {
      label: node.dept_name,
      key: node.id,
      ...(children.length ? { children } : {})
    };
  });
}

function payload() {
  return {
    parent_id: form.parent_id,
    dept_name: form.dept_name.trim(),
    order_num: form.order_num ?? 0,
    leader_id: form.leader_id,
    phone_number: form.phone_number.trim() || null,
    status: form.status,
    remark: form.remark.trim() || null
  };
}

async function persist() {
  submitting.value = true;
  try {
    const data = payload();
    const { error } = props.dept
      ? await updateDept(props.dept.id, data)
      : await createDept(data);
    if (error) return;

    window.$message?.success(props.dept ? '已保存' : '已创建');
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
    content: `确认保存部门「${form.dept_name.trim()}」的修改？`,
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
    :title="isEdit ? '编辑部门' : '新建部门'"
    style="width: min(640px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm ref="formRef" :model="form" :rules="rules" label-placement="top">
      <div class="grid gap-x-14px sm:grid-cols-2">
        <NFormItem v-if="!isRootDept" class="sm:col-span-2" label="上级部门" path="parent_id">
          <NTreeSelect
            v-model:value="form.parent_id"
            :options="deptSelectOptions"
            clearable
            filterable
            placeholder="根部门"
          />
        </NFormItem>
        <NFormItem label="部门名称" path="dept_name" required>
          <NInput
            v-model:value="form.dept_name"
            maxlength="64"
            placeholder="例如：研发部"
            show-count
          />
        </NFormItem>
        <NFormItem label="显示顺序" path="order_num" required>
          <NInputNumber v-model:value="form.order_num" class="w-full" :min="0" :precision="0" />
        </NFormItem>
        <NFormItem label="负责人" path="leader_id">
          <NSelect
            v-model:value="form.leader_id"
            :options="leaderOptions"
            clearable
            filterable
            placeholder="选择负责人"
          />
        </NFormItem>
        <NFormItem label="部门状态" path="status">
          <NRadioGroup v-model:value="form.status">
            <NRadioButton value="0">正常</NRadioButton>
            <NRadioButton value="1">停用</NRadioButton>
          </NRadioGroup>
        </NFormItem>
        <NFormItem class="sm:col-span-2" label="联系电话" path="phone_number">
          <NInput
            v-model:value="form.phone_number"
            maxlength="32"
            placeholder="例如：021-12345678"
          />
        </NFormItem>
      </div>
      <NFormItem label="备注" path="remark">
        <NInput
          v-model:value="form.remark"
          type="textarea"
          :autosize="{ minRows: 2, maxRows: 4 }"
          maxlength="500"
          placeholder="补充部门职责、协作方式等信息"
          show-count
        />
      </NFormItem>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton :disabled="submitting" @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">
          {{ isEdit ? '保存修改' : '创建部门' }}
        </NButton>
      </div>
    </template>
  </NModal>
</template>
