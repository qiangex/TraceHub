<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { createOpsServer, updateOpsServer } from '@/service/api';
import {
  OPS_ENVIRONMENT_TYPES,
  OPS_SERVER_STATUSES,
  OPS_SERVER_TYPES
} from '@/constants/ops';

defineOptions({
  name: 'OpsUnitServerDialog'
});

const props = defineProps<{
  unitId: number;
  server?: Api.Ops.Server | null;
}>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const submitting = ref(false);
const clearSecret = ref(false);
const form = reactive<Api.Ops.ServerCreatePayload>({
  name: '',
  environment_type: 'production',
  server_type: 'vm',
  host: '',
  ssh_port: 22,
  os: '',
  login_username: '',
  secret: '',
  status: 'running',
  remark: ''
});

const isEdit = computed(() => Boolean(props.server));
const environmentOptions = OPS_ENVIRONMENT_TYPES.map(item => ({ label: item.label, value: item.value }));
const statusOptions = OPS_SERVER_STATUSES.map(item => ({ label: item.label, value: item.value }));

watch(visible, open => {
  if (!open) return;

  clearSecret.value = false;
  Object.assign(form, {
    name: props.server?.name ?? '',
    environment_type: props.server?.environment_type ?? 'production',
    server_type: props.server?.server_type ?? 'vm',
    host: props.server?.host ?? '',
    ssh_port: props.server?.ssh_port ?? 22,
    os: props.server?.os ?? '',
    login_username: props.server?.login_username ?? '',
    secret: '',
    status: props.server?.status ?? 'running',
    remark: props.server?.remark ?? ''
  });
});

function save() {
  if (submitting.value) return;
  if (!form.name.trim() || !form.host.trim()) {
    window.$message?.warning('请填写服务器名称和地址');
    return;
  }
  window.$dialog?.warning({
    title: isEdit.value ? '确认保存服务器修改' : '确认新增服务器',
    content: `确认保存服务器「${form.name.trim() || '未命名'}」的信息？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: persist
  });
}

async function persist() {
  if (submitting.value) return;
  if (!form.name.trim() || !form.host.trim()) {
    window.$message?.warning('请填写服务器名称和地址');
    return;
  }

  const payload: Api.Ops.ServerCreatePayload = {
    name: form.name.trim(),
    environment_type: form.environment_type,
    server_type: form.server_type,
    host: form.host.trim(),
    ssh_port: form.ssh_port,
    os: form.os?.trim() || null,
    login_username: form.login_username?.trim() || null,
    secret: form.secret?.trim() || null,
    status: form.status,
    remark: form.remark?.trim() || null
  };

  submitting.value = true;
  try {
    const { error } = props.server
      ? await updateOpsServer(props.server.id, {
          ...payload,
          secret: form.secret?.trim() || undefined,
          clear_secret: clearSecret.value
        })
      : await createOpsServer(props.unitId, payload);
    if (error) return;

    window.$message?.success(props.server ? '服务器信息已保存' : '服务器已创建');
    emit('saved');
    visible.value = false;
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
    :title="isEdit ? '编辑服务器' : '新增服务器'"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="104">
      <div class="grid grid-cols-2 gap-x-14px">
        <NFormItem label="服务器名称" required>
          <NInput v-model:value="form.name" maxlength="128" placeholder="例如：生产主服务器" />
        </NFormItem>
        <NFormItem label="环境类型">
          <NSelect v-model:value="form.environment_type" :options="environmentOptions" />
        </NFormItem>
        <NFormItem label="服务器类型">
          <NSelect v-model:value="form.server_type" :options="OPS_SERVER_TYPES" />
        </NFormItem>
        <NFormItem label="服务器地址" required>
          <NInput v-model:value="form.host" maxlength="255" placeholder="IP 或域名" />
        </NFormItem>
        <NFormItem label="SSH 端口">
          <NInputNumber v-model:value="form.ssh_port" :min="1" :max="65535" class="w-full" />
        </NFormItem>
        <NFormItem label="操作系统">
          <NInput v-model:value="form.os" maxlength="128" placeholder="例如：Ubuntu 24.04" />
        </NFormItem>
        <NFormItem label="登录账号">
          <NInput v-model:value="form.login_username" maxlength="128" />
        </NFormItem>
        <NFormItem label="登录密码">
          <NInput
            v-model:value="form.secret"
            type="password"
            show-password-on="click"
            maxlength="512"
            :placeholder="props.server?.has_secret ? '留空表示不修改' : '可稍后补充'"
          />
        </NFormItem>
        <NFormItem v-if="isEdit" label="密码操作">
          <NCheckbox v-model:checked="clearSecret">清空已保存密码</NCheckbox>
        </NFormItem>
        <NFormItem label="运行状态">
          <NSelect v-model:value="form.status" :options="statusOptions" />
        </NFormItem>
        <NFormItem label="备注" class="col-span-2">
          <NInput v-model:value="form.remark" type="textarea" :rows="3" maxlength="1000" show-count />
        </NFormItem>
      </div>
    </NForm>

    <template #footer>
      <div class="flex justify-end gap-8px">
        <NButton @click="visible = false">取消</NButton>
        <NButton type="primary" :loading="submitting" @click="save">保存</NButton>
      </div>
    </template>
  </NModal>
</template>
