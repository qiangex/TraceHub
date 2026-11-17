<script setup lang="ts">
import { computed, h, ref } from 'vue';
import { NButton, NCheckbox, NTag } from 'naive-ui';
import {
  deleteOpsServer,
  restoreOpsServer
} from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_SECRET_VIEW,
  PERM_OPS_SERVER_ADD,
  PERM_OPS_SERVER_EDIT,
  PERM_OPS_SERVER_REMOVE,
  PERM_OPS_UNIT_DELETE_APPROVE
} from '@/constants/permissions';
import { OPS_ENVIRONMENT_TYPES, OPS_SERVER_STATUSES } from '@/constants/ops';
import { formatDateTime } from '@/utils/common';
import { colorOf, labelOf } from '@/utils/option';
import { useBoolean } from '@sa/hooks';
import SvgIcon from '@/components/common/svg-icon.vue';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';
import OpsUnitSecretDialog from './ops-unit-secret-dialog.vue';
import OpsUnitServerDialog from './ops-unit-server-dialog.vue';

defineOptions({
  name: 'OpsUnitServerPanel'
});

const props = defineProps<{
  unitId: number;
  servers: Api.Ops.Server[];
  unitLocked: boolean;
  unitPending: boolean;
  unitDeleted: boolean;
}>();
const emit = defineEmits<{ changed: [] }>();

const { hasAuth, hasMenuAccess } = useAuth();
const showDeleted = ref(false);
const editingServer = ref<Api.Ops.Server | null>(null);
const secretTarget = ref<Api.Ops.Server | null>(null);
const { bool: formVisible, setTrue: openForm, setFalse: closeForm } = useBoolean();
const { bool: secretVisible, setTrue: openSecret, setFalse: closeSecret } = useBoolean();

const canAdd = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_SERVER_ADD) &&
    !props.unitPending &&
    !props.unitDeleted
);
const canEdit = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_SERVER_EDIT) &&
    !props.unitPending &&
    !props.unitDeleted
);
const isAdmin = computed(() => hasAuth(PERM_OPS_UNIT_DELETE_APPROVE));
const canRemove = computed(
  () =>
    hasMenuAccess(OPS_MENU_KEYS) &&
    hasAuth(PERM_OPS_SERVER_REMOVE) &&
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
const activeCount = computed(() => props.servers.filter(server => !server.deleted_at).length);
const deletedCount = computed(() => props.servers.filter(server => server.deleted_at).length);
const rows = computed(() =>
  showDeleted.value ? props.servers : props.servers.filter(server => !server.deleted_at)
);

const columns = computed(() => [
  {
    title: '序号',
    key: 'index',
    width: 54,
    fixed: 'left' as const,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (_row: Api.Ops.Server, index: number) => `${index + 1}`
  },
  {
    title: '服务器',
    key: 'name',
    width: 260,
    fixed: 'left' as const,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) =>
      h('div', { class: 'flex min-w-0 flex-col gap-3px' }, [
        h('div', { class: 'flex items-center gap-5px' }, [
          h('span', { class: 'truncate text-12.5px font-600 text-ink', title: row.name }, row.name),
          h(
            NTag,
            {
              size: 'tiny',
              bordered: false,
              color: {
                color: `${colorOf(OPS_ENVIRONMENT_TYPES, row.environment_type)}16`,
                textColor: colorOf(OPS_ENVIRONMENT_TYPES, row.environment_type)
              }
            },
            { default: () => labelOf(OPS_ENVIRONMENT_TYPES, row.environment_type) }
          ),
          row.deleted_at ? h(NTag, { size: 'tiny', bordered: false }, { default: () => '已删除' }) : null
        ]),
        h('span', { class: 'text-10.5px text-muted' }, row.server_type)
      ])
  },
  {
    title: '地址',
    key: 'host',
    width: 180,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) =>
      h('div', { class: 'flex flex-col gap-3px font-mono text-11px' }, [
        h('span', { class: 'text-ink-soft' }, row.host),
        h('span', { class: 'text-muted' }, `SSH ${row.ssh_port}`)
      ])
  },
  {
    title: '系统 / 账号',
    key: 'os',
    width: 170,
    align: 'left' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) =>
      h('div', { class: 'flex flex-col gap-3px text-11.5px' }, [
        h('span', { class: 'text-ink-soft' }, row.os ?? '-'),
        h('span', { class: 'font-mono text-10.5px text-muted' }, row.login_username ?? '未填写账号')
      ])
  },
  {
    title: '密码',
    key: 'secret',
    width: 130,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) => {
      if (!row.has_secret) return h('span', { class: 'text-11px text-muted' }, '未保存');
      if (!canRevealSecret.value || row.deleted_at) {
        return h('span', { class: 'font-mono text-11px text-muted' }, row.secret_masked ?? '••••••••');
      }
      return h(
        NButton,
        { size: 'tiny', quaternary: true, type: 'primary', onClick: () => revealSecret(row) },
        { default: () => '查看' }
      );
    }
  },
  {
    title: '状态',
    key: 'status',
    width: 86,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) => {
      const color = colorOf(OPS_SERVER_STATUSES, row.status);
      return h(
        NTag,
        { size: 'tiny', bordered: false, color: { color: `${color}16`, textColor: color } },
        { default: () => labelOf(OPS_SERVER_STATUSES, row.status) }
      );
    }
  },
  {
    title: '更新时间',
    key: 'updated_at',
    width: 144,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) => formatDateTime(row.updated_at)
  },
  {
    title: '操作',
    key: 'actions',
    width: 190,
    fixed: 'right' as const,
    align: 'center' as const,
    titleAlign: 'center' as const,
    render: (row: Api.Ops.Server) => renderActions(row)
  }
]);

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? 120), 0)
);

function renderActions(row: Api.Ops.Server) {
  const actions = [];
  if (!row.deleted_at && canEdit.value) {
    actions.push(
      renderTableAction({
        label: '编辑',
        icon: 'mdi:pencil-outline',
        onClick: () => editServer(row)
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
  editingServer.value = null;
  openForm();
}

function editServer(server: Api.Ops.Server) {
  editingServer.value = server;
  openForm();
}

function revealSecret(server: Api.Ops.Server) {
  secretTarget.value = server;
  openSecret();
}

function confirmRemove(server: Api.Ops.Server) {
  window.$dialog?.warning({
    title: '删除服务器',
    content: `确认把「${server.name}」移入服务器回收站？服务器下存在程序或数据库时需先处理关联数据。`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteOpsServer(server.id);
      if (error) return;
      window.$message?.success('服务器已移入回收站');
      emit('changed');
    }
  });
}

function confirmRestore(server: Api.Ops.Server) {
  window.$dialog?.warning({
    title: '恢复服务器',
    content: `确认恢复「${server.name}」？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreOpsServer(server.id);
      if (error) return;
      window.$message?.success('服务器已恢复');
      emit('changed');
    }
  });
}
</script>

<template>
  <section class="ops-tab-panel">
    <header class="ops-tab-panel__head">
      <div class="ops-tab-panel__title">
        <span class="ops-tab-panel__icon"><SvgIcon icon="mdi:layers-triple-outline" /></span>
        <div>
          <h2>服务器</h2>
          <p>一台服务器只保存一份登录信息，程序部署单独维护。</p>
        </div>
      </div>
      <div class="flex shrink-0 items-center gap-10px whitespace-nowrap">
        <NCheckbox v-if="deletedCount" v-model:checked="showDeleted" size="small">
          显示已删除（{{ deletedCount }}）
        </NCheckbox>
        <NButton v-if="canAdd" size="small" type="primary" @click="openCreate">
          <template #icon><SvgIcon icon="mdi:plus" /></template>
          新增服务器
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
      <SvgIcon icon="mdi:layers-triple-outline" />
      <span>{{ activeCount ? '暂无匹配的服务器' : '还没有服务器记录' }}</span>
    </div>

    <OpsUnitServerDialog
      v-model:visible="formVisible"
      :unit-id="props.unitId"
      :server="editingServer"
      @saved="emit('changed')"
      @update:visible="value => !value && closeForm()"
    />
    <OpsUnitSecretDialog
      v-model:visible="secretVisible"
      kind="server"
      :target-id="secretTarget?.id ?? null"
      :title="`服务器密码 · ${secretTarget?.name ?? ''}`"
      @update:visible="value => !value && closeSecret()"
    />
  </section>
</template>
