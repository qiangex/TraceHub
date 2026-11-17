<script setup lang="ts">
import { computed, h, ref } from 'vue';
import { useBoolean } from '@sa/hooks';
import { NButton, NCheckbox, NTag } from 'naive-ui';
import { deleteOpsDatabase, restoreOpsDatabase } from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_DATABASE_ADD,
  PERM_OPS_DATABASE_EDIT,
  PERM_OPS_DATABASE_REMOVE,
  PERM_OPS_SECRET_VIEW,
  PERM_OPS_UNIT_DELETE_APPROVE
} from '@/constants/permissions';
import { OPS_DATABASE_STATUSES, OPS_DATABASE_TYPES } from '@/constants/ops';
import { formatDateTime } from '@/utils/common';
import { colorOf, labelOf } from '@/utils/option';
import SvgIcon from '@/components/common/svg-icon.vue';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';
import OpsUnitDatabaseDialog from './ops-unit-database-dialog.vue';
import OpsUnitSecretDialog from './ops-unit-secret-dialog.vue';

defineOptions({
  name: 'OpsUnitDatabasePanel'
});

const props = defineProps<{
  unitId: number;
  databases: Api.Ops.Database[];
  servers: Api.Ops.Server[];
  deployments: Api.Ops.Deployment[];
  unitLocked: boolean;
  unitPending: boolean;
  unitDeleted: boolean;
}>();
const emit = defineEmits<{ changed: [] }>();

const { hasAuth, hasMenuAccess } = useAuth();
const showDeleted = ref(false);
const editingDatabase = ref<Api.Ops.Database | null>(null);
const secretTarget = ref<Api.Ops.Database | null>(null);
const { bool: formVisible, setTrue: openForm, setFalse: closeForm } = useBoolean();
const { bool: secretVisible, setTrue: openSecret, setFalse: closeSecret } = useBoolean();

const isAdmin = computed(() => hasAuth(PERM_OPS_UNIT_DELETE_APPROVE));
const canAdd = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_DATABASE_ADD) &&
    !props.unitPending &&
    !props.unitDeleted
);
const canEdit = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_DATABASE_EDIT) &&
    !props.unitPending &&
    !props.unitDeleted
);
const canRemove = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_DATABASE_REMOVE) &&
    !props.unitPending &&
    !props.unitDeleted &&
    (!props.unitLocked || isAdmin.value)
);
const canRevealSecret = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_SECRET_VIEW) &&
    !props.unitPending &&
    !props.unitDeleted
);
const activeCount = computed(() => props.databases.filter(item => !item.deleted_at).length);
const deletedCount = computed(() => props.databases.filter(item => item.deleted_at).length);
const rows = computed(() =>
  showDeleted.value ? props.databases : props.databases.filter(item => !item.deleted_at)
);
const serverMap = computed(() => new Map(props.servers.map(server => [server.id, server])));
const deploymentMap = computed(() => new Map(props.deployments.map(item => [item.id, item])));
const databaseTypeMap = computed(() => new Map(OPS_DATABASE_TYPES.map(item => [item.value, item.label])));

const columns = computed(() => [
  {
    title: '序号',
    key: 'index',
    width: 54,
    fixed: 'left' as const,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (_row: Api.Ops.Database, index: number) => `${index + 1}`
  },
  {
    title: '数据库',
    key: 'name',
    width: 230,
    fixed: 'left' as const,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) =>
      h('div', { class: 'flex min-w-0 flex-col gap-3px' }, [
        h('div', { class: 'flex min-w-0 items-center gap-5px' }, [
          h('span', { class: 'truncate text-12.5px font-600 text-ink', title: row.name }, row.name),
          h(
            NTag,
            { size: 'tiny', bordered: false, type: 'info' },
            { default: () => databaseTypeMap.value.get(row.db_type) ?? row.db_type }
          ),
          row.version ? h('span', { class: 'text-10.5px text-muted' }, row.version) : null,
          row.deleted_at ? h(NTag, { size: 'tiny', bordered: false }, { default: () => '已删除' }) : null
        ]),
        h('span', { class: 'truncate text-10.5px text-muted' }, row.purpose ?? '未填写用途')
      ])
  },
  {
    title: '连接地址',
    key: 'host',
    width: 200,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) =>
      h('div', { class: 'flex flex-col gap-3px font-mono text-11px' }, [
        h('span', { class: 'text-ink-soft' }, `${row.host}:${row.port}`),
        h('span', { class: 'text-muted' }, row.database_name)
      ])
  },
  {
    title: '账号 / 密码',
    key: 'account',
    width: 150,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) => {
      const username = h('span', { class: 'font-mono text-11px text-ink-soft' }, row.username ?? '未填写账号');
      if (!row.has_secret) {
        return h('div', { class: 'flex flex-col items-center gap-3px' }, [
          username,
          h('span', { class: 'text-10.5px text-muted' }, '未保存密码')
        ]);
      }
      if (!canRevealSecret.value || row.deleted_at) {
        return h('div', { class: 'flex flex-col items-center gap-3px' }, [
          username,
          h('span', { class: 'font-mono text-10.5px text-muted' }, row.secret_masked ?? '••••••••')
        ]);
      }
      return h('div', { class: 'flex flex-col items-center gap-2px' }, [
        username,
        h(
          NButton,
          { size: 'tiny', quaternary: true, type: 'primary', onClick: () => revealSecret(row) },
          { default: () => '查看密码' }
        )
      ]);
    }
  },
  {
    title: '所在服务器',
    key: 'server',
    width: 160,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) => {
      const server = row.server_id ? serverMap.value.get(row.server_id) : null;
      return server
        ? h('div', { class: 'flex flex-col gap-3px text-11.5px' }, [
            h('span', { class: 'text-ink-soft' }, server.name),
            h('span', { class: 'font-mono text-10.5px text-muted' }, server.host)
          ])
        : h('span', { class: 'text-11px text-muted' }, '独立 / 云数据库');
    }
  },
  {
    title: '关联部署',
    key: 'deployments',
    width: 180,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) => {
      const names = row.deployment_ids
        .map(id => deploymentMap.value.get(id)?.app_name ?? `部署 #${id}`)
        .slice(0, 2);
      const rest = Math.max(0, row.deployment_ids.length - names.length);
      if (!names.length) return h('span', { class: 'text-11px text-muted' }, '未关联');
      return h('div', { class: 'flex flex-wrap gap-4px' }, [
        ...names.map(name => h(NTag, { size: 'tiny', bordered: false }, { default: () => name })),
        rest ? h(NTag, { size: 'tiny', bordered: false }, { default: () => `+${rest}` }) : null
      ]);
    }
  },
  {
    title: '备份',
    key: 'backup',
    width: 170,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) =>
      h('div', { class: 'flex flex-col gap-3px text-11px' }, [
        h('span', { class: 'truncate text-ink-soft', title: row.backup_policy ?? '' }, row.backup_policy ?? '未设置策略'),
        h('span', { class: 'text-10.5px text-muted' }, `最近 ${formatDateTime(row.last_backup_at)}`)
      ])
  },
  {
    title: '状态',
    key: 'status',
    width: 86,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) => {
      const color = colorOf(OPS_DATABASE_STATUSES, row.status);
      return h(
        NTag,
        { size: 'tiny', bordered: false, color: { color: `${color}16`, textColor: color } },
        { default: () => labelOf(OPS_DATABASE_STATUSES, row.status) }
      );
    }
  },
  {
    title: '操作',
    key: 'actions',
    width: 180,
    fixed: 'right' as const,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Database) => renderActions(row)
  }
]);

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? 120), 0)
);

function renderActions(row: Api.Ops.Database) {
  const actions = [];
  if (!row.deleted_at && canEdit.value) {
    actions.push(
      renderTableAction({
        label: '编辑',
        icon: 'mdi:pencil-outline',
        onClick: () => editDatabase(row)
      })
    );
  }
  if (row.deleted_at && canEdit.value) {
    actions.push(
      renderTableAction({
        label: '恢复',
        icon: 'mdi:restore',
        onClick: () => confirmRestore(row)
      })
    );
  }
  if (!row.deleted_at && canRemove.value) {
    actions.push(
      renderTableAction({
        label: '删除',
        icon: 'mdi:delete-outline',
        type: 'error',
        onClick: () => confirmRemove(row)
      })
    );
  }
  if (!actions.length) return h('span', { class: 'text-11px text-muted' }, '仅可查看');
  return renderTableActions(actions);
}

function openCreate() {
  editingDatabase.value = null;
  openForm();
}

function editDatabase(database: Api.Ops.Database) {
  editingDatabase.value = database;
  openForm();
}

function revealSecret(database: Api.Ops.Database) {
  secretTarget.value = database;
  openSecret();
}

function confirmRemove(database: Api.Ops.Database) {
  window.$dialog?.warning({
    title: '删除数据库记录',
    content: `确认把「${database.name}」移入数据库回收站？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteOpsDatabase(database.id);
      if (error) return;
      window.$message?.success('数据库记录已移入回收站');
      emit('changed');
    }
  });
}

function confirmRestore(database: Api.Ops.Database) {
  window.$dialog?.warning({
    title: '恢复数据库记录',
    content: `确认恢复「${database.name}」？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreOpsDatabase(database.id);
      if (error) return;
      window.$message?.success('数据库记录已恢复');
      emit('changed');
    }
  });
}
</script>

<template>
  <section class="ops-tab-panel">
    <header class="ops-tab-panel__head">
      <div class="ops-tab-panel__title">
        <span class="ops-tab-panel__icon"><SvgIcon icon="mdi:database-outline" /></span>
        <div>
          <h2>数据库</h2>
          <p>数据库独立保存账号密码，可与多套程序部署关联。</p>
        </div>
      </div>
      <div class="flex shrink-0 items-center gap-10px whitespace-nowrap">
        <NCheckbox v-if="deletedCount" v-model:checked="showDeleted" size="small">
          显示已删除（{{ deletedCount }}）
        </NCheckbox>
        <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新增数据库
        </NButton>
      </div>
    </header>

    <div class="ops-tab-panel__table">
      <NDataTable
        :columns="columns"
        :data="rows"
        :row-key="row => row.id"
        :row-class-name="row => (row.deleted_at ? 'ops-row-deleted' : '')"
        :scroll-x="tableScrollX"
        :single-line="false"
        bordered
        size="small"
      />
    </div>

    <div v-if="!rows.length" class="ops-empty-inline">
      <SvgIcon icon="mdi:database-outline" />
      <span>{{ activeCount ? '暂无匹配的数据库' : '还没有数据库记录' }}</span>
    </div>

    <OpsUnitDatabaseDialog
      v-model:visible="formVisible"
      :unit-id="props.unitId"
      :database="editingDatabase"
      :servers="props.servers"
      :deployments="props.deployments"
      @saved="emit('changed')"
      @update:visible="value => !value && closeForm()"
    />
    <OpsUnitSecretDialog
      v-model:visible="secretVisible"
      kind="database"
      :target-id="secretTarget?.id ?? null"
      :title="`数据库密码 · ${secretTarget?.name ?? ''}`"
      @update:visible="value => !value && closeSecret()"
    />
  </section>
</template>
