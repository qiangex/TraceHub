<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeSelectOption } from 'naive-ui';
import { createProject, updateProject } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { PROJECT_STATUS_OPTIONS, projectStatusOf } from './project-status';

defineOptions({
  name: 'ProjectFormDialog'
});

/** 项目新建 / 编辑表单。页面只负责开关，字段和提交都在这里。 */
const props = defineProps<{ project?: Api.Project.ListItem | null }>();

const emit = defineEmits<{ saved: [] }>();

const visible = defineModel<boolean>('visible', { required: true });

const metaStore = useMetaStore();
const authStore = useAuthStore();
const submitting = ref(false);

const form = reactive<Api.Project.Payload & { name: string }>({
  name: '',
  description: '',
  dept_id: null,
  owner_id: null,
  status: 'active'
});

const isEdit = computed(() => Boolean(props.project));
const deptOptions = computed(() => toDeptOptions(metaStore.depts));

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    name: props.project?.name ?? '',
    description: props.project?.description ?? '',
    dept_id: props.project?.dept_id ?? authStore.userInfo.deptId,
    owner_id: props.project?.owner?.id ?? null,
    status: projectStatusOf(props.project?.status)
  });
});

function toDeptOptions(nodes: Api.Dept.Brief[]): TreeSelectOption[] {
  return nodes.map(node => {
    const children = toDeptOptions(node.children ?? []);
    return {
      label: node.dept_name,
      key: node.id,
      disabled: node.status === '1' && node.id !== form.dept_id,
      ...(children.length ? { children } : {})
    };
  });
}

async function save() {
  if (!form.name.trim() || submitting.value) return;

  submitting.value = true;
  try {
    const payload: Api.Project.Payload = {
      name: form.name.trim(),
      description: form.description || null,
      dept_id: form.dept_id,
      owner_id: form.owner_id,
      status: form.status
    };

    const { error } = props.project
      ? await updateProject(props.project.id, payload)
      : await createProject(payload as Api.Project.Payload & { name: string });

    if (error) return;

    window.$message?.success(props.project ? '已保存' : '已创建');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!form.name.trim()) {
    window.$message?.warning('请填写项目名称');
    return;
  }

  if (!props.project) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存项目「${form.name.trim()}」的修改？`,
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
    :title="isEdit ? '编辑项目' : '新建项目'"
    style="width: min(480px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="72">
      <NFormItem label="名称" required>
        <NInput v-model:value="form.name" maxlength="60" placeholder="例如：客户 A 交付" />
      </NFormItem>
      <NFormItem label="描述">
        <NInput v-model:value="form.description" type="textarea" :rows="3" />
      </NFormItem>
      <NFormItem label="归属部门">
        <NTreeSelect
          v-model:value="form.dept_id"
          :options="deptOptions"
          clearable
          filterable
          default-expand-all
          placeholder="默认使用本人部门"
        />
      </NFormItem>
      <NFormItem label="负责人">
        <NSelect v-model:value="form.owner_id" :options="metaStore.userOptions" clearable filterable />
      </NFormItem>
      <NFormItem label="项目状态">
        <NSelect v-model:value="form.status" :options="PROJECT_STATUS_OPTIONS" />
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
