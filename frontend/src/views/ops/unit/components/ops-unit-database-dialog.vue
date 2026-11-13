<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue';
import { createOpsDatabase, updateOpsDatabase } from '@/service/api';
import { OPS_DATABASE_STATUSES, OPS_DATABASE_TYPES } from '@/constants/ops';
import { opsDateTimeToTimestamp, timestampToOpsDateTime } from '@/utils/ops';

defineOptions({
  name: 'OpsUnitDatabaseDialog'
});

/** 运维数据库记录；密码留空表示不修改，清空需显式勾选。 */
const props = defineProps<{
  unitId: number;
  database?: Api.Ops.Database | null;
  servers: Api.Ops.Server[];
  deployments: Api.Ops.Deployment[];
}>();
const emit = defineEmits<{ saved: [] }>();
const visible = defineModel<boolean>('visible', { required: true });

const submitting = ref(false);
const clearSecret = ref(false);
const lastBackupAt = ref<number | null>(null);
const form = reactive({
  server_id: null as number | null,
  name: '',
  db_type: 'postgresql',
  host: '',
  port: 5432,
  database_name: '',
  username: '',
  secret: '',
  version: '',
  purpose: '',
  backup_policy: '',
  status: 'running' as Api.Ops.DatabaseStatus,
  remark: '',
  deployment_ids: [] as number[]
});

const isEdit = computed(() => Boolean(props.database));
const serverOptions = computed(() =>
  props.servers.map(server => ({
    label: `${server.name} · ${server.host}${server.deleted_at ? '（已删除）' : ''}`,
    value: server.id,
    disabled: Boolean(server.deleted_at && server.id !== props.database?.server_id)
  }))
);
const deploymentOptions = computed(() =>
  props.deployments.map(deployment => ({
    label: `${deployment.app_name}${deployment.app_version ? ` · ${deployment.app_version}` : ''}${deployment.deleted_at ? '（已删除）' : ''}`,
    value: deployment.id,
    disabled: Boolean(deployment.deleted_at && !props.database?.deployment_ids.includes(deployment.id))
  }))
);
const statusOptions = OPS_DATABASE_STATUSES.map(item => ({ label: item.label, value: item.value }));

watch(visible, open => {
  if (!open) return;

  const target = props.database;
  clearSecret.value = false;
  lastBackupAt.value = opsDateTimeToTimestamp(target?.last_backup_at);
  Object.assign(form, {
    server_id: target?.server_id ?? null,
    name: target?.name ?? '',
    db_type: target?.db_type ?? 'postgresql',
    host: target?.host ?? '',
    port: target?.port ?? 5432,
    database_name: target?.database_name ?? '',
    username: target?.username ?? '',
    secret: '',
    version: target?.version ?? '',
    purpose: target?.purpose ?? '',
    backup_policy: target?.backup_policy ?? '',
    status: target?.status ?? 'running',
    remark: target?.remark ?? '',
    deployment_ids: [...(target?.deployment_ids ?? [])]
  });
});

function save() {
  if (submitting.value) return;
  if (!form.name.trim() || !form.host.trim() || !form.database_name.trim()) {
    window.$message?.warning('请填写数据库名称、主机和实际库名');
    return;
  }
  window.$dialog?.warning({
    title: isEdit.value ? '确认保存数据库修改' : '确认新增数据库',
    content: `确认保存数据库「${form.name.trim() || '未命名'}」的信息？`,
    positiveText: '确认保存',
    negativeText: '取消',
    onPositiveClick: persist
  });
}

async function persist() {
  if (submitting.value) return;
  if (!form.name.trim() || !form.host.trim() || !form.database_name.trim()) {
    window.$message?.warning('请填写数据库名称、主机和实际库名');
    return;
  }

  const payload: Api.Ops.DatabaseCreatePayload = {
    server_id: form.server_id,
    name: form.name.trim(),
    db_type: form.db_type,
    host: form.host.trim(),
    port: form.port,
    database_name: form.database_name.trim(),
    username: form.username.trim() || null,
    secret: form.secret.trim() || null,
    version: form.version.trim() || null,
    purpose: form.purpose.trim() || null,
    backup_policy: form.backup_policy.trim() || null,
    last_backup_at: timestampToOpsDateTime(lastBackupAt.value),
    status: form.status,
    remark: form.remark.trim() || null,
    deployment_ids: form.deployment_ids
  };

  submitting.value = true;
  try {
    const { error } = props.database
      ? await updateOpsDatabase(props.database.id, {
          ...payload,
          secret: form.secret.trim() || undefined,
          clear_secret: clearSecret.value
        })
      : await createOpsDatabase(props.unitId, payload);
    if (error) return;

    window.$message?.success(props.database ? '数据库信息已保存' : '数据库已创建');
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
    :title="isEdit ? '编辑数据库' : '新增数据库'"
    style="width: min(760px, calc(100vw - 32px)); max-height: calc(100vh - 32px)"
  >
    <NForm label-placement="left" label-width="104">
      <div class="grid grid-cols-2 gap-x-14px">
        <NFormItem label="记录名称" required>
          <NInput v-model:value="form.name" maxlength="128" placeholder="例如：生产主库" />
        </NFormItem>
        <NFormItem label="数据库类型">
          <NSelect v-model:value="form.db_type" :options="OPS_DATABASE_TYPES" filterable />
        </NFormItem>
        <NFormItem label="所在服务器">
          <NSelect
            v-model:value="form.server_id"
            :options="serverOptions"
            clearable
            filterable
            placeholder="云数据库或独立实例可留空"
          />
        </NFormItem>
        <NFormItem label="主机地址" required>
          <NInput v-model:value="form.host" maxlength="255" placeholder="IP 或域名" />
        </NFormItem>
        <NFormItem label="端口">
          <NInputNumber v-model:value="form.port" :min="1" :max="65535" class="w-full" />
        </NFormItem>
        <NFormItem label="实际库名" required>
          <NInput v-model:value="form.database_name" maxlength="128" />
        </NFormItem>
        <NFormItem label="用户名">
          <NInput v-model:value="form.username" maxlength="128" />
        </NFormItem>
        <NFormItem label="密码">
          <NInput
            v-model:value="form.secret"
            type="password"
            show-password-on="click"
            maxlength="512"
            :placeholder="props.database?.has_secret ? '留空表示不修改' : '可稍后补充'"
          />
        </NFormItem>
        <NFormItem v-if="isEdit" label="密码操作">
          <NCheckbox v-model:checked="clearSecret">清空已保存密码</NCheckbox>
        </NFormItem>
        <NFormItem label="数据库版本">
          <NInput v-model:value="form.version" maxlength="64" placeholder="例如：16.4" />
        </NFormItem>
        <NFormItem label="用途">
          <NInput v-model:value="form.purpose" maxlength="255" placeholder="例如：业务主库" />
        </NFormItem>
        <NFormItem label="备份策略">
          <NInput v-model:value="form.backup_policy" maxlength="255" placeholder="例如：每日全量，保留 7 天" />
        </NFormItem>
        <NFormItem label="最近备份">
          <NDatePicker
            v-model:value="lastBackupAt"
            class="w-full"
            type="datetime"
            clearable
            placeholder="选择最近备份时间"
          />
        </NFormItem>
        <NFormItem label="运行状态">
          <NSelect v-model:value="form.status" :options="statusOptions" />
        </NFormItem>
        <NFormItem label="关联部署" class="col-span-2">
          <NSelect
            v-model:value="form.deployment_ids"
            :options="deploymentOptions"
            multiple
            clearable
            filterable
            placeholder="可关联多套程序部署"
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
