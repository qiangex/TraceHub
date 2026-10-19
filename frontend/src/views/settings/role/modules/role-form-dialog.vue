<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeOption, TreeSelectOption } from 'naive-ui';
import { createRole, fetchRoleDetail, updateRole } from '@/service/api';

defineOptions({
  name: 'RoleFormDialog'
});

const props = defineProps<{
  role?: Api.Role.Role | null;
  menuTree: Api.Menu.Node[];
  deptOptions: Api.Dept.Brief[];
}>();

const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });
const submitting = ref(false);
const detailLoading = ref(false);
const menuCheckedKeys = ref<Array<string | number>>([]);
const deptCheckedKeys = ref<Array<string | number>>([]);

const form = reactive({
  role_name: '',
  role_key: '',
  role_sort: 0,
  data_scope: '1',
  menu_check_strictly: true,
  dept_check_strictly: true,
  status: '0' as '0' | '1',
  remark: ''
});

const isEdit = computed(() => Boolean(props.role));
const isBuiltinAdmin = computed(() => props.role?.is_builtin && props.role.role_key === 'admin');
const menuOptions = computed(() => toMenuOptions(props.menuTree));
const deptSelectOptions = computed(() => toDeptOptions(props.deptOptions));

const dataScopeOptions = [
  { label: '全部数据', value: '1' },
  { label: '自定义部门', value: '2' },
  { label: '本部门', value: '3' },
  { label: '本部门及以下', value: '4' },
  { label: '仅本人', value: '5' },
  { label: '本部门及以下或本人', value: '6' }
];

watch(visible, async open => {
  if (!open) return;

  Object.assign(form, {
    role_name: props.role?.role_name ?? '',
    role_key: props.role?.role_key ?? '',
    role_sort: props.role?.role_sort ?? 0,
    data_scope: props.role?.data_scope ?? '1',
    menu_check_strictly: props.role?.menu_check_strictly ?? true,
    dept_check_strictly: props.role?.dept_check_strictly ?? true,
    status: props.role?.status ?? '0',
    remark: props.role?.remark ?? ''
  });
  menuCheckedKeys.value = [];
  deptCheckedKeys.value = [];

  if (!props.role) return;
  detailLoading.value = true;
  try {
    const { data: detail } = await fetchRoleDetail(props.role.id);
    if (!detail) return;
    Object.assign(form, {
      role_name: detail.role_name,
      role_key: detail.role_key,
      role_sort: detail.role_sort,
      data_scope: detail.data_scope,
      menu_check_strictly: detail.menu_check_strictly,
      dept_check_strictly: detail.dept_check_strictly,
      status: detail.status,
      remark: detail.remark ?? ''
    });
    menuCheckedKeys.value = detail.menu_ids;
    deptCheckedKeys.value = detail.dept_ids;
  } finally {
    detailLoading.value = false;
  }
});

function toMenuOptions(nodes: Api.Menu.Node[]): TreeOption[] {
  return nodes.map(node => ({
    key: node.id,
    label: node.menu_name,
    children: toMenuOptions(node.children)
  }));
}

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => ({
    label: node.dept_name,
    key: node.id,
    children: toDeptOptions(node.children)
  }));
}

function payload() {
  return {
    role_name: form.role_name.trim(),
    role_key: form.role_key.trim(),
    role_sort: form.role_sort,
    data_scope: form.data_scope,
    menu_check_strictly: form.menu_check_strictly,
    dept_check_strictly: form.dept_check_strictly,
    status: form.status,
    remark: form.remark.trim() || null,
    menu_ids: menuCheckedKeys.value.map(Number),
    dept_ids: form.data_scope === '2' ? deptCheckedKeys.value.map(Number) : []
  };
}

async function save() {
  if (!form.role_name.trim() || !form.role_key.trim()) {
    window.$message?.warning('角色名称和角色标识都需要填写');
    return;
  }

  submitting.value = true;
  try {
    const data = payload();
    const { error } = props.role ? await updateRole(props.role.id, data) : await createRole(data);
    if (error) return;

    window.$message?.success(props.role ? '已保存' : '已创建');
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
    content: `确认保存角色「${form.role_name}」的修改？`,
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
    :title="isEdit ? '编辑角色' : '新建角色'"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NSpin :show="detailLoading">
      <NForm label-placement="top">
        <div class="grid gap-x-12px sm:grid-cols-2">
          <NFormItem label="角色名称" required>
            <NInput v-model:value="form.role_name" placeholder="例如：项目经理" />
          </NFormItem>
          <NFormItem label="角色标识" required>
            <NInput
              v-model:value="form.role_key"
              :disabled="isBuiltinAdmin"
              placeholder="例如：project_manager"
            />
          </NFormItem>
          <NFormItem label="显示顺序">
            <NInputNumber v-model:value="form.role_sort" class="w-full" :min="0" />
          </NFormItem>
          <NFormItem label="数据范围">
            <NSelect v-model:value="form.data_scope" :options="dataScopeOptions" />
          </NFormItem>
          <NFormItem label="状态">
            <NSelect
              v-model:value="form.status"
              :disabled="isBuiltinAdmin"
              :options="[
                { label: '正常', value: '0' },
                { label: '停用', value: '1' }
              ]"
            />
          </NFormItem>
          <NFormItem label="树选择">
            <div class="flex flex-col gap-6px">
              <NCheckbox v-model:checked="form.menu_check_strictly">菜单父子联动</NCheckbox>
              <NCheckbox v-model:checked="form.dept_check_strictly">部门父子联动</NCheckbox>
            </div>
          </NFormItem>
        </div>

        <NFormItem v-if="form.data_scope === '2'" label="自定义部门">
          <NTreeSelect
            v-model:value="deptCheckedKeys"
            class="w-full"
            :options="deptSelectOptions"
            multiple
            checkable
            clearable
            placeholder="选择角色可访问的部门"
          />
        </NFormItem>

        <NFormItem label="菜单权限">
          <div class="max-h-300px w-full overflow-auto rd-8px border border-line p-10px">
            <NTree
              v-model:checked-keys="menuCheckedKeys"
              block-line
              cascade
              checkable
              :check-strictly="!form.menu_check_strictly"
              :data="menuOptions"
              default-expand-all
            />
          </div>
        </NFormItem>

        <NFormItem label="备注">
          <NInput v-model:value="form.remark" type="textarea" :autosize="{ minRows: 2, maxRows: 4 }" maxlength="500" />
        </NFormItem>
      </NForm>
    </NSpin>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>
