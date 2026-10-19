<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeSelectOption } from 'naive-ui';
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

const form = reactive({
  parent_id: null as number | null,
  dept_name: '',
  order_num: 0,
  leader_id: null as number | null,
  phone_number: '',
  email: '',
  status: '0' as '0' | '1',
  remark: ''
});

const isEdit = computed(() => Boolean(props.dept));
const deptSelectOptions = computed(() => toDeptOptions(props.deptOptions));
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
    email: props.dept?.email ?? '',
    status: props.dept?.status ?? '0',
    remark: props.dept?.remark ?? ''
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
    parent_id: form.parent_id,
    dept_name: form.dept_name.trim(),
    order_num: form.order_num,
    leader_id: form.leader_id,
    phone_number: form.phone_number.trim() || null,
    email: form.email.trim() || null,
    status: form.status,
    remark: form.remark.trim() || null
  };
}

async function save() {
  if (!form.dept_name.trim()) {
    window.$message?.warning('部门名称不能为空');
    return;
  }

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

function submit() {
  if (!isEdit.value) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存部门「${form.dept_name}」的修改？`,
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
    :title="isEdit ? '编辑部门' : '新建部门'"
    style="width: min(560px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="top">
      <div class="grid gap-x-12px sm:grid-cols-2">
        <NFormItem label="上级部门">
          <NTreeSelect
            v-model:value="form.parent_id"
            :options="deptSelectOptions"
            clearable
            placeholder="不选表示根部门"
          />
        </NFormItem>
        <NFormItem label="部门名称" required>
          <NInput v-model:value="form.dept_name" placeholder="例如：研发部" />
        </NFormItem>
        <NFormItem label="负责人">
          <NSelect v-model:value="form.leader_id" :options="leaderOptions" filterable clearable placeholder="选择负责人" />
        </NFormItem>
        <NFormItem label="显示顺序">
          <NInputNumber v-model:value="form.order_num" class="w-full" :min="0" />
        </NFormItem>
        <NFormItem label="联系电话">
          <NInput v-model:value="form.phone_number" placeholder="选填" />
        </NFormItem>
        <NFormItem label="邮箱">
          <NInput v-model:value="form.email" placeholder="选填" />
        </NFormItem>
        <NFormItem label="状态">
          <NSelect
            v-model:value="form.status"
            :options="[
              { label: '正常', value: '0' },
              { label: '停用', value: '1' }
            ]"
          />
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
