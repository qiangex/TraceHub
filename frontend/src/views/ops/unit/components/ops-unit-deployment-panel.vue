<script setup lang="ts">
import { computed, h, ref } from 'vue';
import { useBoolean } from '@sa/hooks';
import { NCheckbox, NTag } from 'naive-ui';
import { deleteOpsDeployment, restoreOpsDeployment } from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_DEPLOYMENT_ADD,
  PERM_OPS_DEPLOYMENT_EDIT,
  PERM_OPS_DEPLOYMENT_REMOVE,
  PERM_OPS_UNIT_DELETE_APPROVE
} from '@/constants/permissions';
import { OPS_DEPLOYMENT_STATUSES } from '@/constants/ops';
import { formatDateTime } from '@/utils/common';
import { colorOf, labelOf } from '@/utils/option';
import SvgIcon from '@/components/common/svg-icon.vue';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';
import OpsUnitDeploymentDialog from './ops-unit-deployment-dialog.vue';

defineOptions({
  name: 'OpsUnitDeploymentPanel'
});

const props = defineProps<{
  deployments: Api.Ops.Deployment[];
  servers: Api.Ops.Server[];
  databases: Api.Ops.Database[];
  unitLocked: boolean;
  unitPending: boolean;
  unitDeleted: boolean;
}>();
const emit = defineEmits<{ changed: [] }>();

const { hasAuth, hasMenuAccess } = useAuth();
const showDeleted = ref(false);
const editingDeployment = ref<Api.Ops.Deployment | null>(null);
const { bool: formVisible, setTrue: openForm, setFalse: closeForm } = useBoolean();

const isAdmin = computed(() => hasAuth(PERM_OPS_UNIT_DELETE_APPROVE));
const canAdd = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_DEPLOYMENT_ADD) &&
    !props.unitPending &&
    !props.unitDeleted
);
const canEdit = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_DEPLOYMENT_EDIT) &&
    !props.unitPending &&
    !props.unitDeleted
);
const canRemove = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_DEPLOYMENT_REMOVE) &&
    !props.unitPending &&
    !props.unitDeleted &&
    (!props.unitLocked || isAdmin.value)
);
const activeCount = computed(() => props.deployments.filter(item => !item.deleted_at).length);
const deletedCount = computed(() => props.deployments.filter(item => item.deleted_at).length);
const rows = computed(() =>
  showDeleted.value ? props.deployments : props.deployments.filter(item => !item.deleted_at)
);
const serverMap = computed(() => new Map(props.servers.map(server => [server.id, server])));
const databaseMap = computed(() => new Map(props.databases.map(database => [database.id, database])));

const columns = computed(() => [
  {
    title: '序号',
    key: 'index',
    width: 54,
    fixed: 'left' as const,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (_row: Api.Ops.Deployment, index: number) => `${index + 1}`
  },
  {
    title: '程序',
    key: 'app_name',
    width: 230,
    fixed: 'left' as const,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) =>
      h('div', { class: 'flex min-w-0 flex-col gap-3px' }, [
        h('div', { class: 'flex min-w-0 items-center gap-5px' }, [
          h('span', { class: 'truncate text-12.5px font-600 text-ink', title: row.app_name }, row.app_name),
          row.app_version
            ? h(NTag, { size: 'tiny', bordered: false, type: 'info' }, { default: () => row.app_version })
            : null,
          row.deleted_at ? h(NTag, { size: 'tiny', bordered: false }, { default: () => '已删除' }) : null
        ]),
        h('span', { class: 'truncate font-mono text-10.5px text-muted', title: row.install_path ?? '' }, row.install_path ?? '未填写安装位置')
      ])
  },
  {
    title: '服务器',
    key: 'server',
    width: 180,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) => {
      const server = serverMap.value.get(row.server_id);
      return h('div', { class: 'flex flex-col gap-3px text-11.5px' }, [
        h('span', { class: 'text-ink-soft' }, server?.name ?? `服务器 #${row.server_id}`),
        h('span', { class: 'font-mono text-10.5px text-muted' }, server?.host ?? '-')
      ]);
    }
  },
  {
    title: '部署人 / 时间',
    key: 'deployer',
    width: 158,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) =>
      h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
        h('span', { class: 'text-ink-soft' }, row.deployer_name ?? '-'),
        h('span', { class: 'text-muted' }, formatDateTime(row.deployed_at))
      ])
  },
  {
    title: '关联数据库',
    key: 'databases',
    width: 190,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) => {
      const names = row.database_ids
        .map(id => databaseMap.value.get(id)?.name ?? `数据库 #${id}`)
        .slice(0, 2);
      const rest = Math.max(0, row.database_ids.length - names.length);
      if (!names.length) return h('span', { class: 'text-11px text-muted' }, '未关联');
      return h('div', { class: 'flex flex-wrap gap-4px' }, [
        ...names.map(name => h(NTag, { size: 'tiny', bordered: false }, { default: () => name })),
        rest ? h(NTag, { size: 'tiny', bordered: false }, { default: () => `+${rest}` }) : null
      ]);
    }
  },
  {
    title: '状态',
    key: 'status',
    width: 86,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) => {
      const color = colorOf(OPS_DEPLOYMENT_STATUSES, row.status);
      return h(
        NTag,
        { size: 'tiny', bordered: false, color: { color: `${color}16`, textColor: color } },
        { default: () => labelOf(OPS_DEPLOYMENT_STATUSES, row.status) }
      );
    }
  },
  {
    title: '更新时间',
    key: 'updated_at',
    width: 144,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) => formatDateTime(row.updated_at)
  },
  {
    title: '操作',
    key: 'actions',
    width: 180,
    fixed: 'right' as const,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Deployment) => renderActions(row)
  }
]);

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? 120), 0)
);

function renderActions(row: Api.Ops.Deployment) {
  const actions = [];
  if (!row.deleted_at && canEdit.value) {
    actions.push(
      renderTableAction({
        label: '编辑',
        icon: 'mdi:pencil-outline',
        onClick: () => editDeployment(row)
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
  if (!props.servers.some(server => !server.deleted_at)) {
    window.$message?.warning('请先新增一台服务器，再登记程序部署');
    return;
  }
  editingDeployment.value = null;
  openForm();
}

function editDeployment(deployment: Api.Ops.Deployment) {
  editingDeployment.value = deployment;
  openForm();
}

function confirmRemove(deployment: Api.Ops.Deployment) {
  window.$dialog?.warning({
    title: '删除程序部署',
    content: `确认把「${deployment.app_name}」移入部署回收站？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteOpsDeployment(deployment.id);
      if (error) return;
      window.$message?.success('程序部署已移入回收站');
      emit('changed');
    }
  });
}

function confirmRestore(deployment: Api.Ops.Deployment) {
  window.$dialog?.warning({
    title: '恢复程序部署',
    content: `确认恢复「${deployment.app_name}」？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreOpsDeployment(deployment.id);
      if (error) return;
      window.$message?.success('程序部署已恢复');
      emit('changed');
    }
  });
}
</script>

<template>
  <section class="ops-tab-panel">
    <header class="ops-tab-panel__head">
      <div class="ops-tab-panel__title">
        <span class="ops-tab-panel__icon"><SvgIcon icon="mdi:playlist-check" /></span>
        <div>
          <h2>程序部署</h2>
          <p>一套程序的一次部署一条记录，可关联多套数据库。</p>
        </div>
      </div>
      <div class="flex shrink-0 items-center gap-10px whitespace-nowrap">
        <NCheckbox v-if="deletedCount" v-model:checked="showDeleted" size="small">
          显示已删除（{{ deletedCount }}）
        </NCheckbox>
        <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新增部署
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
      <SvgIcon icon="mdi:playlist-check" />
      <span>{{ activeCount ? '暂无匹配的程序部署' : '还没有程序部署记录' }}</span>
    </div>

    <OpsUnitDeploymentDialog
      v-model:visible="formVisible"
      :deployment="editingDeployment"
      :servers="props.servers"
      :databases="props.databases"
      @saved="emit('changed')"
      @update:visible="value => !value && closeForm()"
    />
  </section>
</template>
