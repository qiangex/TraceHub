<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { createOpsDeployment, updateOpsDeployment } from '@/service/api';
import { OPS_DEPLOYMENT_STATUSES } from '@/constants/ops';
import { useMetaStore } from '@/store/modules/meta';
import { timestampToOpsDateTime, opsDateTimeToTimestamp } from '@/utils/ops';

defineOptions({
  name: 'OpsUnitDeploymentDialog'
});

/** 一套程序的一次部署；编辑时不允许更换服务器，避免破坏部署归属。 */
const props = defineProps<{
  deployment?: Api.Ops.Deployment | null;
  servers: Api.Ops.Server[];
  databases: Api.Ops.Database[];
}>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const metaStore = useMetaStore();
const submitting = ref(false);
const serverId = ref<number | null>(null);
const deployedAt = ref<number | null>(null);
const form = reactive({
  app_name: '',
  app_version: '',
  install_path: '',
  deployer_id: null as number | null,
  status: 'running' as Api.Ops.DeploymentStatus,
  remark: '',
  database_ids: [] as number[]
});

const isEdit = computed(() => Boolean(props.deployment));
const serverOptions = computed(() =>
  props.servers.map(server => ({
    label: `${server.name} · ${server.host}${server.deleted_at ? '（已删除）' : ''}`,
    value: server.id,
    disabled: Boolean(server.deleted_at && server.id !== props.deployment?.server_id)
  }))
);
const databaseOptions = computed(() =>
  props.databases.map(database => ({
    label: `${database.name} · ${database.database_name}${database.deleted_at ? '（已删除）' : ''}`,
    value: database.id,
    disabled: Boolean(database.deleted_at && !props.deployment?.database_ids.includes(database.id))
  }))
);
const statusOptions = OPS_DEPLOYMENT_STATUSES.map(item => ({ label: item.label, value: item.value }));

watch(visible, open => {
  if (!open) return;

  const target = props.deployment;
  serverId.value = target?.server_id ?? props.servers[0]?.id ?? null;
  deployedAt.value = opsDateTimeToTimestamp(target?.deployed_at);
  Object.assign(form, {
    app_name: target?.app_name ?? '',
    app_version: target?.app_version ?? '',
    install_path: target?.install_path ?? '',
    deployer_id: target?.deployer_id ?? null,
    status: target?.status ?? 'running',
    remark: target?.remark ?? '',
    database_ids: [...(target?.database_ids ?? [])]
  });
});

function save() {
  if (submitting.value) return;
  if (!isEdit.value && !serverId.value) {
    window.$message?.warning('请先选择部署服务器');
    return;
  }
  if (!form.app_name.trim()) {
    window.$message?.warning('请填写程序名称');
    return;
  }
  window.$dialog?.warning({
    title: isEdit.value ? '确认保存部署修改' : '确认新增程序部署',
    content: `确认保存程序部署「${form.app_name.trim() || '未命名'}」的信息？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: persist
  });
}

async function persist() {
  if (submitting.value) return;
  if (!isEdit.value && !serverId.value) {
    window.$message?.warning('请先选择部署服务器');
    return;
  }
  if (!form.app_name.trim()) {
    window.$message?.warning('请填写程序名称');
    return;
  }

  const payload: Api.Ops.DeploymentCreatePayload = {
    app_name: form.app_name.trim(),
    app_version: form.app_version.trim() || null,
    install_path: form.install_path.trim() || null,
    deployer_id: form.deployer_id,
    deployed_at: timestampToOpsDateTime(deployedAt.value),
    status: form.status,
    remark: form.remark.trim() || null,
    database_ids: form.database_ids
  };

  submitting.value = true;
  try {
    const { error } = props.deployment
      ? await updateOpsDeployment(props.deployment.id, payload)
      : await createOpsDeployment(Number(serverId.value), payload);
    if (error) return;

    window.$message?.success(props.deployment ? '程序部署已保存' : '程序部署已创建');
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
    :title="isEdit ? '编辑程序部署' : '新增程序部署'"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="104">
      <div class="grid grid-cols-2 gap-x-14px">
        <NFormItem label="所属服务器" required>
          <NSelect
            v-model:value="serverId"
            :options="serverOptions"
            :disabled="isEdit"
            filterable
            placeholder="选择部署服务器"
          />
        </NFormItem>
        <NFormItem label="程序名称" required>
          <NInput v-model:value="form.app_name" maxlength="128" placeholder="例如：TraceHub API" />
        </NFormItem>
        <NFormItem label="程序版本">
          <NInput v-model:value="form.app_version" maxlength="64" placeholder="例如：v2.3.0" />
        </NFormItem>
        <NFormItem label="安装位置">
          <NInput v-model:value="form.install_path" maxlength="512" placeholder="例如：/opt/tracehub/api" />
        </NFormItem>
        <NFormItem label="部署人">
          <NSelect
            v-model:value="form.deployer_id"
            :options="metaStore.userOptions"
            clearable
            filterable
            placeholder="选择内部部署人员"
          />
        </NFormItem>
        <NFormItem label="部署时间">
          <NDatePicker
            v-model:value="deployedAt"
            class="w-full"
            type="datetime"
            clearable
            placeholder="选择部署时间"
          />
        </NFormItem>
        <NFormItem label="运行状态">
          <NSelect v-model:value="form.status" :options="statusOptions" />
        </NFormItem>
        <NFormItem label="关联数据库">
          <NSelect
            v-model:value="form.database_ids"
            :options="databaseOptions"
            multiple
            clearable
            filterable
            placeholder="可关联多个数据库"
          />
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
