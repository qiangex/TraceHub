<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import type { FlatResponseData } from '@sa/axios';
import { NPagination } from 'naive-ui';
import type { PaginationProps } from 'naive-ui';
import {
  approveOpsDeleteRequest,
  cancelOpsDeleteRequest,
  fetchOpsDeleteRequests,
  rejectOpsDeleteRequest
} from '@/service/api';
import { useAuth } from '@/hooks/business/use-auth';
import { useAuthStore } from '@/store/modules/auth';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { OPS_MENU_KEYS } from '@/constants/menu-access';
import { PERM_OPS_UNIT_DELETE_APPROVE, PERM_OPS_UNIT_REMOVE } from '@/constants/permissions';
import { formatDateTime } from '@/utils/common';
import { opsChangedBus } from '@/utils/event-bus';
import SvgIcon from '@/components/common/svg-icon.vue';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';
import OpsUnitsTableToolbar from './ops-units-table-toolbar.vue';

defineOptions({
  name: 'OpsUnitsRequestTable'
});

const emit = defineEmits<{
  totalChange: [total: number];
  changed: [];
}>();

type RequestListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Ops.DeleteRequest>>;
const router = useRouter();
const authStore = useAuthStore();
const { hasAuth, hasMenuAccess } = useAuth();

const canApprove = computed(
  () => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_DELETE_APPROVE)
);
const canCancel = computed(() => hasMenuAccess(OPS_MENU_KEYS) && hasAuth(PERM_OPS_UNIT_REMOVE));
const density = ref<'small' | 'medium' | 'large'>('small');
let tablePagination: PaginationProps = { page: 1, pageSize: 10 };

const { columns, columnChecks, data, loading, pagination, mobilePagination, getData, getDataByPage } =
  useNaivePaginatedTable<RequestListResponse, Api.Ops.DeleteRequest>({
  api: (): Promise<RequestListResponse> =>
    fetchOpsDeleteRequests({
      status: 'pending',
      page: tablePagination.page,
      pageSize: tablePagination.pageSize
    }),
  transform: pageResultTransform,
  immediate: false,
  columns: () => [
    {
      title: '序号',
      key: 'index',
      width: 54,
      align: 'center',
      titleAlign: 'center',
      render: (_row, index) => `${rowNumberOf(index)}`
    },
    {
      title: '被运维单位',
      key: 'unit',
      width: 260,
      fixed: 'left',
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h(
          'button',
          {
            type: 'button',
            class:
              'min-w-0 cursor-pointer truncate border-0 bg-transparent p-0 text-left text-13px font-600 text-ink hover:text-primary',
            title: row.unit_name ?? row.unit_code ?? `单位 #${row.unit_id}`,
            onClick: () => openUnit(row.unit_id)
          },
          row.unit_name ?? row.unit_code ?? `单位 #${row.unit_id}`
        )
    },
    {
      title: '申请人 / 时间',
      key: 'requester',
      width: 170,
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
          h('span', { class: 'text-ink-soft' }, row.requester_name),
          h('span', { class: 'text-muted' }, formatDateTime(row.requested_at))
        ])
    },
    {
      title: '删除原因',
      key: 'reason',
      minWidth: 260,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('span', { class: 'line-clamp-2 text-12px leading-19px text-ink-soft', title: row.reason }, row.reason)
    },
    {
      title: '操作',
      key: 'actions',
      width: 160,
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

function openUnit(unitId: number) {
  router.push({ name: 'ops_unit', params: { id: unitId } });
}

function renderActions(row: Api.Ops.DeleteRequest) {
  const actions = [];
  if (canApprove.value) {
    actions.push(
      renderTableAction({
        label: '通过',
        icon: 'mdi:check-circle-outline',
        type: 'primary',
        onClick: () => confirmApprove(row)
      }),
      renderTableAction({
        label: '驳回',
        icon: 'mdi:close-circle-outline',
        type: 'error',
        onClick: () => confirmReject(row)
      })
    );
  }
  if (!canApprove.value && canCancel.value && String(row.requester_id) === authStore.userInfo.userId) {
    actions.push(
      renderTableAction({
        label: '撤回',
        icon: 'mdi:undo-variant',
        onClick: () => confirmCancel(row)
      })
    );
  }
  if (!actions.length) {
    actions.push(h('span', { class: 'text-12px text-muted' }, '仅可查看'));
  }
  return renderTableActions(actions);
}

function actionWithConfirm(
  title: string,
  content: string,
  run: () => Promise<void>,
  positiveText = '确认'
) {
  window.$dialog?.warning({
    title,
    content,
    positiveText,
    negativeText: '取消',
    onPositiveClick: run
  });
}

function confirmApprove(row: Api.Ops.DeleteRequest) {
  actionWithConfirm(
    '审批通过删除申请',
    `确认批准删除「${row.unit_name ?? row.unit_code ?? row.unit_id}」？通过后单位进入回收站，不会立即物理删除。`,
    async () => {
      const { error } = await approveOpsDeleteRequest(row.id, {});
      if (error) return;
      window.$message?.success('已通过，单位已移入回收站');
      opsChangedBus.emit(row.unit_id);
      await refresh();
      emit('changed');
    }
  );
}

function confirmReject(row: Api.Ops.DeleteRequest) {
  actionWithConfirm(
    '驳回删除申请',
    `确认驳回「${row.unit_name ?? row.unit_code ?? row.unit_id}」的删除申请？单位将恢复可编辑状态。`,
    async () => {
      const { error } = await rejectOpsDeleteRequest(row.id, {});
      if (error) return;
      window.$message?.success('已驳回');
      opsChangedBus.emit(row.unit_id);
      await refresh();
      emit('changed');
    }
  );
}

function confirmCancel(row: Api.Ops.DeleteRequest) {
  actionWithConfirm(
    '撤回删除申请',
    '确认撤回本次删除申请？单位将恢复可编辑状态。',
    async () => {
      const { error } = await cancelOpsDeleteRequest(row.id, {});
      if (error) return;
      window.$message?.success('已撤回');
      opsChangedBus.emit(row.unit_id);
      await refresh();
      emit('changed');
    }
  );
}

async function refresh() {
  await getDataByPage(1);
}

defineExpose({ refresh, getData });

onMounted(getData);
</script>

<template>
  <div class="flex h-full min-h-0 flex-col">
    <OpsUnitsTableToolbar
      v-model:columns="columnChecks"
      v-model:density="density"
    />
    <div class="min-h-240px flex-1 overflow-hidden rd-10px border border-line">
      <NDataTable
        remote
        flex-height
        class="h-full"
        :columns="columns"
        :data="data"
        :loading="loading"
        :pagination="false"
        :row-key="row => row.id"
        :scroll-x="tableScrollX"
        :single-line="false"
        :bordered="false"
        :striped="true"
        :size="density"
      >
        <template #empty>
          <div class="flex flex-col items-center gap-8px py-40px text-center">
            <SvgIcon icon="mdi:clipboard-check-outline" class="text-30px text-muted" />
            <p class="m-0 text-13px font-550 text-ink">没有待审批的删除申请</p>
            <p class="m-0 max-w-420px text-11px leading-relaxed text-muted">
              创建人提交锁定单位删除申请后，会在这里等待管理员确认。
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
