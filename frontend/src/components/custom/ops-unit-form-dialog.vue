<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import type { TreeSelectOption } from 'naive-ui';
import { createOpsUnit, updateOpsUnit } from '@/service/api';
import { useAuthStore } from '@/store/modules/auth';
import { useMetaStore } from '@/store/modules/meta';
import { OPS_UNIT_STATUSES } from '@/constants/ops';

defineOptions({
  name: 'OpsUnitFormDialog'
});

/** 被运维单位新建 / 编辑表单。 */
const props = defineProps<{ unit?: Api.Ops.UnitDetail | null }>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const authStore = useAuthStore();
const metaStore = useMetaStore();
const submitting = ref(false);

type UnitForm = Omit<Api.Ops.UnitCreatePayload, 'code'> & { code: string };

const form = reactive<UnitForm>({
  code: '',
  name: '',
  short_name: '',
  unit_type: 'client',
  industry: '',
  region: '',
  status: 'active',
  dept_id: null,
  owner_id: null,
  contact_name: '',
  contact_phone: '',
  contact_email: '',
  address: '',
  remark: ''
});

const isEdit = computed(() => Boolean(props.unit));
const statusOptions = OPS_UNIT_STATUSES.map(item => ({ label: item.label, value: item.value }));
const deptOptions = computed(() => toDeptOptions(metaStore.depts));

watch(visible, open => {
  if (!open) return;

  Object.assign(form, {
    code: props.unit?.code ?? '',
    name: props.unit?.name ?? '',
    short_name: props.unit?.short_name ?? '',
    unit_type: props.unit?.unit_type ?? 'client',
    industry: props.unit?.industry ?? '',
    region: props.unit?.region ?? '',
    status: props.unit?.status ?? 'active',
    dept_id: props.unit?.dept_id ?? authStore.userInfo.deptId,
    owner_id: props.unit?.owner?.id ?? null,
    contact_name: props.unit?.contact_name ?? '',
    contact_phone: props.unit?.contact_phone ?? '',
    contact_email: props.unit?.contact_email ?? '',
    address: props.unit?.address ?? '',
    remark: props.unit?.remark ?? ''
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

function normalizedPayload(): Api.Ops.UnitCreatePayload {
  return {
    code: form.code.trim().toUpperCase() || null,
    name: form.name.trim(),
    short_name: form.short_name?.trim() || null,
    unit_type: form.unit_type?.trim() || 'client',
    industry: form.industry?.trim() || null,
    region: form.region?.trim() || null,
    status: form.status,
    dept_id: form.dept_id,
    owner_id: form.owner_id,
    contact_name: form.contact_name?.trim() || null,
    contact_phone: form.contact_phone?.trim() || null,
    contact_email: form.contact_email?.trim() || null,
    address: form.address?.trim() || null,
    remark: form.remark?.trim() || null
  };
}

async function save() {
  if (submitting.value) return;

  const payload = normalizedPayload();
  if (!payload.name) {
    window.$message?.warning('请填写单位名称');
    return;
  }
  if (payload.code && !/^[A-Za-z0-9_-]+$/.test(payload.code)) {
    window.$message?.warning('单位编码只能使用字母、数字、下划线和短横线');
    return;
  }

  submitting.value = true;
  try {
    const { error } = props.unit
      ? await updateOpsUnit(props.unit.id, payload)
      : await createOpsUnit(payload);
    if (error) return;

    window.$message?.success(props.unit ? '单位信息已保存' : '单位已创建');
    emit('saved');
    visible.value = false;
  } finally {
    submitting.value = false;
  }
}

function submit() {
  if (!props.unit) {
    void save();
    return;
  }

  window.$dialog?.warning({
    title: '确认保存修改',
    content: `确认保存「${form.name.trim()}」的单位信息？`,
    positiveText: '确认',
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
    :title="isEdit ? '编辑运维单位' : '新建运维单位'"
    style="width: min(820px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="84">
      <NGrid :cols="2" :x-gap="16">
        <NGridItem>
          <NFormItem label="单位编码">
            <NInput v-model:value="form.code" maxlength="64" placeholder="选填，例如：ACME" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="单位名称" required>
            <NInput v-model:value="form.name" maxlength="255" placeholder="被运维单位全称" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="单位简称">
            <NInput v-model:value="form.short_name" maxlength="128" placeholder="对内简称" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="单位状态">
            <NSelect v-model:value="form.status" :options="statusOptions" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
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
        </NGridItem>
        <NGridItem>
          <NFormItem label="运维负责人">
            <NSelect v-model:value="form.owner_id" :options="metaStore.userOptions" clearable filterable />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="行业">
            <NInput v-model:value="form.industry" maxlength="64" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="区域">
            <NInput v-model:value="form.region" maxlength="64" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="联系人">
            <NInput v-model:value="form.contact_name" maxlength="64" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="联系电话">
            <NInput v-model:value="form.contact_phone" maxlength="32" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="联系邮箱">
            <NInput v-model:value="form.contact_email" maxlength="255" />
          </NFormItem>
        </NGridItem>
        <NGridItem>
          <NFormItem label="单位地址">
            <NInput v-model:value="form.address" maxlength="255" />
          </NFormItem>
        </NGridItem>
        <NGridItem :span="2">
          <NFormItem label="备注">
            <NInput v-model:value="form.remark" type="textarea" :rows="3" maxlength="1000" show-count />
          </NFormItem>
        </NGridItem>
      </NGrid>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="submit">保存</NButton>
      </div>
    </template>
  </NModal>
</template>
