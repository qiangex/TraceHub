<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import type { FlatResponseData } from '@sa/axios';
import { NPagination, NTag } from 'naive-ui';
import type { PaginationProps } from 'naive-ui';
import { deleteOpsUnit, fetchOpsUnits, lockOpsUnit, purgeOpsUnits, restoreOpsUnit, unlockOpsUnit } from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { useAuthStore } from '@/store/modules/auth';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import {
  PERM_OPS_UNIT_DELETE_APPROVE,
  PERM_OPS_UNIT_LOCK,
  PERM_OPS_UNIT_PURGE,
  PERM_OPS_UNIT_REMOVE,
  PERM_OPS_UNIT_RESTORE
} from '@/constants/permissions';
import { formatDateTime } from '@/utils/common';
import { opsRemainingDays } from '@/utils/ops';
import SvgIcon from '@/components/common/svg-icon.vue';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';
import OpsUnitsTableToolbar from './ops-units-table-toolbar.vue';

type SorterState = {
  columnKey?: string | number;
  order: 'ascend' | 'descend' | false;
};

defineOptions({
  name: 'OpsUnitsUnitTable'
});

/** 全部 / 回收站两张视图共用的单位表格。 */
const props = defineProps<{
  view: 'all' | 'trash';
  filters: Api.Ops.UnitFilters;
}>();

const emit = defineEmits<{
  requestDelete: [unit: Api.Ops.UnitBrief];
  totalChange: [total: number];
  selectionChange: [count: number];
  sortChange: [sort: string];
  changed: [];
}>();

type UnitListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Ops.UnitBrief>>;
const router = useRouter();
const authStore = useAuthStore();
const { hasAuth, hasMenuAccess } = useAuth();

const canRemoveUnits = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_REMOVE)
);
const canRestoreUnits = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_RESTORE)
);
const canPurgeUnits = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_PURGE)
);
const canLockUnits = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_LOCK)
);
const canApproveDelete = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_DELETE_APPROVE)
);
const density = ref<'small' | 'medium' | 'large'>('small');
const checkedRowKeys = ref<Array<string | number>>([]);
let tablePagination: PaginationProps = { page: 1, pageSize: 10 };

function sortOrderOf(field: string): 'ascend' | 'descend' | false {
  const current = props.filters.sort ?? '-updated_at';
  if (current.replace(/^[-+]/, '') !== field) return false;
  return current.startsWith('-') ? 'descend' : 'ascend';
}

function nextSort(field: string) {
  const current = props.filters.sort ?? '-updated_at';
  if (current.replace(/^[-+]/, '') !== field) return field;
  return current.startsWith('-') ? '-updated_at' : `-${field}`;
}

const {
  columns,
  columnChecks,
  data,
  loading,
  pagination,
  mobilePagination,
  getData,
  getDataByPage,
  reloadColumns
} =
  useNaivePaginatedTable<UnitListResponse, Api.Ops.UnitBrief>({
  api: (): Promise<UnitListResponse> =>
    fetchOpsUnits({
      ...props.filters,
      deleted: props.view === 'trash' || undefined,
      pending_delete: undefined,
      page: tablePagination.page,
      pageSize: tablePagination.pageSize
    }),
  transform: pageResultTransform,
  immediate: false,
  columns: () => [
    {
      type: 'selection',
      width: 44,
      fixed: 'left',
      align: 'center'
    },
    {
      title: '序号',
      key: 'index',
      width: 54,
      fixed: 'left',
      align: 'center',
      titleAlign: 'center',
      render: (_row, index) => `${rowNumberOf(index)}`
    },
    {
      title: '被运维单位',
      key: 'name',
      width: 260,
      fixed: 'left',
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: sortOrderOf('name'),
      render: row =>
        h('div', { class: 'flex min-w-0 items-center gap-6px' }, [
          h(
            'button',
            {
              type: 'button',
              class:
                'min-w-0 cursor-pointer truncate border-0 bg-transparent p-0 text-left text-13px font-600 text-ink hover:text-primary',
              title: row.name,
              onClick: () => openDetail(row)
            },
            row.name
          ),
          row.is_locked
            ? h(NTag, { size: 'tiny', bordered: false, type: 'warning' }, { default: () => '已锁定' })
            : null,
          row.delete_requested_at
            ? h(
                NTag,
                { size: 'tiny', bordered: false, type: 'error' },
                { default: () => '待管理员确认删除' }
              )
            : null
        ])
    },
    {
      title: '归属部门 / 负责人',
      key: 'owner',
      width: 190,
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
          h('span', { class: 'text-ink-soft' }, row.dept_name ?? '-'),
          h('span', { class: 'text-muted' }, row.owner?.display_name ?? '未指定负责人')
        ])
    },
    {
      title: '服务器',
      key: 'server_count',
      width: 76,
      align: 'center',
      titleAlign: 'center',
      render: row => row.server_count
    },
    {
      title: '程序',
      key: 'deployment_count',
      width: 68,
      align: 'center',
      titleAlign: 'center',
      render: row => row.deployment_count
    },
    {
      title: '数据库',
      key: 'database_count',
      width: 76,
      align: 'center',
      titleAlign: 'center',
      render: row => row.database_count
    },
    {
      title: '更新时间',
      key: 'updated_at',
      width: 144,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: sortOrderOf('updated_at'),
      render: row => formatDateTime(row.updated_at)
    },
    ...(props.view === 'trash'
      ? [
          {
            title: '剩余保留',
            key: 'purge_after',
            width: 100,
            align: 'center' as const,
            titleAlign: 'center' as const,
            render: (row: Api.Ops.UnitBrief) => `${opsRemainingDays(row.purge_after) ?? 0} 天`
          }
        ]
      : []),
    {
      title: '操作',
      key: 'actions',
      width: props.view === 'trash' ? 220 : 180,
      fixed: 'right',
      align: 'center',
      titleAlign: 'center',
      render: row => renderActions(row)
    }
  ],
  paginationProps: { pageSizes: [10, 20, 50, 100] },
  showTotal: false
});
tablePagination = pagination;

const selectedUnits = computed(() =>
  data.value.filter(unit => checkedRowKeys.value.includes(unit.id))
);

watch(
  () => props.view,
  () => {
    checkedRowKeys.value = [];
    reloadColumns();
    void getDataByPage(1);
  }
);

watch(
  () => [pagination.page, pagination.pageSize],
  () => {
    checkedRowKeys.value = [];
  }
);

watch(
  () => props.filters,
  () => {
    checkedRowKeys.value = [];
  },
  { deep: true }
);

watch(
  () => checkedRowKeys.value.length,
  count => emit('selectionChange', count),
  { immediate: true }
);

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

watch(
  () => pagination.itemCount,
  total => emit('totalChange', total ?? 0)
);

function rowNumberOf(rowIndex: number) {
  const { page = 1, pageSize = 10 } = tablePagination;
  return (page - 1) * pageSize + rowIndex + 1;
}

function handleSorter(payload: SorterState | SorterState[] | null) {
  if (!payload || Array.isArray(payload) || !payload.columnKey) return;
  if (payload.columnKey === 'name' || payload.columnKey === 'updated_at') {
    emit('sortChange', nextSort(String(payload.columnKey)));
  }
}

function openDetail(unit: Api.Ops.UnitBrief) {
  router.push({ name: 'ops_unit', params: { id: unit.id } });
}

function renderActions(row: Api.Ops.UnitBrief) {
  const detailButton = renderTableAction({
    label: '详情',
    icon: 'mdi:eye-outline',
    onClick: () => openDetail(row)
  });

  if (props.view === 'trash') {
    return renderTableActions([
      detailButton,
      canRestoreUnits.value
        ? renderTableAction({
            label: '恢复',
            icon: 'mdi:restore',
            onClick: () => confirmRestore(row)
          })
        : null,
      canPurgeUnits.value
        ? renderTableAction({
            label: '彻底删除',
            icon: 'mdi:delete-forever-outline',
            type: 'error',
            onClick: () => confirmPurge(row)
          })
        : null
    ]);
  }

  const isCreator = String(row.created_by_id) === authStore.userInfo.userId;
  const pending = Boolean(row.delete_requested_at);
  const lockButton =
    !pending && canLockUnits.value && isCreator
      ? renderTableAction({
          label: row.is_locked ? '解锁' : '锁定',
          icon: row.is_locked ? 'mdi:lock-open-variant-outline' : 'mdi:lock-outline',
          onClick: () => confirmLock(row)
        })
      : null;
  const deleteButton =
    !pending && canRemoveUnits.value
      ? renderTableAction({
          label: row.is_locked ? '申请删除' : '删除',
          icon: row.is_locked ? 'mdi:delete-alert-outline' : 'mdi:delete-outline',
          type: 'error',
          onClick: () => removeOrRequest(row, isCreator)
        })
      : null;

  return renderTableActions([detailButton, lockButton, deleteButton]);
}

function confirmLock(row: Api.Ops.UnitBrief) {
  const nextLocked = !row.is_locked;
  window.$dialog?.warning({
    title: nextLocked ? '锁定运维单位' : '解锁运维单位',
    content: nextLocked
      ? `锁定后普通用户不能删除「${row.name}」及其关联数据，仍可正常修改。确认锁定？`
      : `确认解锁「${row.name}」？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = row.is_locked ? await unlockOpsUnit(row.id) : await lockOpsUnit(row.id);
      if (error) return;
      window.$message?.success(row.is_locked ? '已解锁' : '已锁定');
      await refresh();
      emit('changed');
    }
  });
}

function removeOrRequest(row: Api.Ops.UnitBrief, isCreator: boolean) {
  if (row.is_locked) {
    if (isCreator || canApproveDelete.value) {
      emit('requestDelete', row);
    } else {
      window.$message?.warning('锁定单位只有创建人或系统管理员可以发起删除申请');
    }
    return;
  }

  window.$dialog?.warning({
    title: '删除运维单位',
    content: `确认将「${row.name}」移入回收站？可在保留期内恢复。`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await deleteOpsUnit(row.id);
      if (error) return;
      window.$message?.success('已移入回收站');
      await refresh();
      emit('changed');
    }
  });
}

function confirmRestore(row: Api.Ops.UnitBrief) {
  window.$dialog?.warning({
    title: '恢复运维单位',
    content: `确认从回收站恢复「${row.name}」？`,
    positiveText: '确认',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await restoreOpsUnit(row.id);
      if (error) return;
      window.$message?.success('已恢复');
      await refresh();
      emit('changed');
    }
  });
}

function confirmPurge(row: Api.Ops.UnitBrief) {
  window.$dialog?.error({
    title: '彻底删除运维单位',
    content: `此操作不可恢复。确认永久删除「${row.name}」及其服务器、部署、数据库、附件和变更记录？`,
    positiveText: '确认彻底删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { error } = await purgeOpsUnits({ ids: [row.id] });
      if (error) return;
      window.$message?.success('已彻底删除并生成删除凭证');
      await refresh();
      emit('changed');
    }
  });
}

function batchRemove() {
  const selected = selectedUnits.value;
  if (!selected.length) return;

  const removable = selected.filter(unit => !unit.is_locked && !unit.delete_requested_at);
  const skipped = selected.length - removable.length;

  if (!removable.length) {
    window.$message?.warning('所选单位均已锁定或等待审批，请单独处理');
    return;
  }

  window.$dialog?.warning({
    title: '批量移入回收站',
    content: `确认将 ${removable.length} 个单位移入回收站？可在保留期内恢复。${
      skipped ? `另有 ${skipped} 个已锁定或待审批的单位会跳过。` : ''
    }`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      let succeeded = 0;
      let failed = 0;

      for (const unit of removable) {
        const { error } = await deleteOpsUnit(unit.id);
        if (error) failed += 1;
        else succeeded += 1;
      }

      if (succeeded) window.$message?.success(`已将 ${succeeded} 个单位移入回收站`);
      if (failed) window.$message?.warning(`${failed} 个单位删除失败，请重试`);
      checkedRowKeys.value = [];
      await refresh();
      emit('changed');
    }
  });
}

function batchRestore() {
  const selected = selectedUnits.value;
  if (!selected.length) return;

  window.$dialog?.warning({
    title: '批量恢复运维单位',
    content: `确认从回收站恢复 ${selected.length} 个单位？`,
    positiveText: '确认恢复',
    negativeText: '取消',
    onPositiveClick: async () => {
      let succeeded = 0;
      let failed = 0;

      for (const unit of selected) {
        const { error } = await restoreOpsUnit(unit.id);
        if (error) failed += 1;
        else succeeded += 1;
      }

      if (succeeded) window.$message?.success(`已恢复 ${succeeded} 个单位`);
      if (failed) window.$message?.warning(`${failed} 个单位恢复失败，请重试`);
      checkedRowKeys.value = [];
      await refresh();
      emit('changed');
    }
  });
}

function batchPurge() {
  const selected = selectedUnits.value;
  if (!selected.length) return;

  window.$dialog?.error({
    title: '批量彻底删除',
    content: `此操作不可恢复。确认永久删除所选 ${selected.length} 个单位及其关联数据，并生成删除凭证？`,
    positiveText: '确认彻底删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      const { data: result, error } = await purgeOpsUnits({ ids: selected.map(unit => unit.id) });
      if (error || !result) return;

      window.$message?.success(`已彻底删除 ${result.purged} 个单位并生成删除凭证`);
      checkedRowKeys.value = [];
      await refresh();
      emit('changed');
    }
  });
}

async function refresh() {
  checkedRowKeys.value = [];
  await getDataByPage(1);
}

defineExpose({ refresh, getData, batchRemove, batchRestore, batchPurge });

onMounted(getData);
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <OpsUnitsTableToolbar
      v-model:columns="columnChecks"
      v-model:density="density"
      :selected-count="checkedRowKeys.length"
    />

    <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
      <NDataTable
        v-model:checked-row-keys="checkedRowKeys"
        remote
        flex-height
        class="h-full"
        :columns="columns"
        :data="data"
        :loading="loading"
        :pagination="false"
        :row-key="row => row.id"
        :row-class-name="row => (row.delete_requested_at ? 'ops-row-pending' : '')"
        :scroll-x="tableScrollX"
        :single-line="false"
        :bordered="false"
        :striped="true"
        :size="density"
        @update:sorter="handleSorter"
      >
        <template #empty>
          <div class="flex flex-col items-center gap-8px py-40px text-center">
            <SvgIcon
              :icon="view === 'trash' ? 'mdi:delete-empty-outline' : 'mdi:server-outline'"
              class="text-30px text-muted"
            />
            <p class="m-0 text-13px font-550 text-ink">
              {{ view === 'trash' ? '回收站里还没有单位' : '没有匹配的运维单位' }}
            </p>
            <p class="m-0 max-w-420px text-11px leading-relaxed text-muted">
              {{
                view === 'trash'
                  ? '移入回收站的单位会在这里保留，可随时恢复。'
                  : '调整筛选条件，或先新建一个被运维单位。'
              }}
            </p>
          </div>
        </template>
      </NDataTable>
    </div>

    <footer v-if="pagination.itemCount" class="mt-12px flex shrink-0 justify-end">
      <NPagination v-bind="mobilePagination" />
    </footer>
  </div>
</template>
