<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue';
import type { FlatResponseData } from '@sa/axios';
import { NPagination, NTag } from 'naive-ui';
import { fetchOpsPurgeRecords } from '@/service/api';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { formatDateTime } from '@/utils/common';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';
import OpsUnitsPurgeDetailDrawer from './ops-units-purge-detail-drawer.vue';
import OpsUnitsTableToolbar from './ops-units-table-toolbar.vue';

defineOptions({
  name: 'OpsUnitsPurgeTable'
});

const emit = defineEmits<{
  totalChange: [total: number];
}>();

type PurgeListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Ops.PurgeRecord>>;
const density = ref<'small' | 'medium' | 'large'>('small');
const detailVisible = ref(false);
const activeRecord = ref<Api.Ops.PurgeRecord | null>(null);

const { columns, columnChecks, data, loading, pagination, mobilePagination, getData, getDataByPage } =
  useNaivePaginatedTable<PurgeListResponse, Api.Ops.PurgeRecord>({
  api: (): Promise<PurgeListResponse> =>
    fetchOpsPurgeRecords(pagination.page, pagination.pageSize),
  transform: pageResultTransform,
  immediate: false,
  columns: () => [
    {
      title: '已删除单位',
      key: 'unit',
      width: 190,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'block w-full truncate text-center text-12.5px font-600 text-ink', title: row.unit_name_snapshot },
          row.unit_name_snapshot
        )
    },
    {
      title: '申请人',
      key: 'requester',
      width: 130,
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
          h('span', { class: 'text-ink-soft' }, row.requester_name ?? '-'),
          h('span', { class: 'text-muted' }, formatDateTime(row.requested_at))
        ])
    },
    {
      title: '审批人',
      key: 'reviewer',
      width: 130,
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
          h('span', { class: 'inline-flex items-center gap-4px text-ink-soft' }, [
            row.reviewer_name ?? '-',
            row.is_self_approved ? h(NTag, { size: 'tiny', bordered: false }, { default: () => '自审' }) : null
          ]),
          h('span', { class: 'text-muted' }, formatDateTime(row.reviewed_at))
        ])
    },
    {
      title: '删除原因',
      key: 'reason',
      minWidth: 240,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'line-clamp-2 text-center text-12px leading-19px text-ink-soft', title: row.reason ?? '' },
          row.reason ?? '-'
        )
    },
    {
      title: '数据量',
      key: 'counts',
      width: 170,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px text-ink-soft' }, [
          h('span', `${row.server_count} 服务器 · ${row.deployment_count} 程序 · ${row.database_count} 数据库`),
          h('span', { class: 'text-muted' }, `${row.attachment_count} 附件 · ${row.change_log_count} 变更`)
        ])
    },
    {
      title: '执行人',
      key: 'purged_by',
      width: 90,
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'block w-full truncate text-11.5px text-ink-soft', title: row.purged_by_name },
          row.purged_by_name
        )
    },
    {
      title: '执行时间',
      key: 'purged_at',
      width: 145,
      align: 'center',
      titleAlign: 'center',
      render: row => formatDateTime(row.purged_at)
    },
    {
      title: '操作',
      key: 'actions',
      width: 100,
      fixed: 'right',
      align: 'center',
      titleAlign: 'center',
      render: row =>
        renderTableActions([
          renderTableAction({
            label: '查看详情',
            icon: 'mdi:eye-outline',
            onClick: () => openDetail(row)
          })
        ])
    }
  ],
  paginationProps: { pageSizes: [10, 20, 50, 100] },
  showTotal: false
});

const tableScrollX = computed(() =>
  columns.value.reduce((total, column) => total + Number(column.width ?? column.minWidth ?? 120), 0)
);

watch(
  () => pagination.itemCount,
  total => emit('totalChange', total ?? 0)
);

function openDetail(row: Api.Ops.PurgeRecord) {
  activeRecord.value = row;
  detailVisible.value = true;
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
            <SvgIcon icon="mdi:file-document-outline" class="text-30px text-muted" />
            <p class="m-0 text-13px font-550 text-ink">还没有删除凭证</p>
            <p class="m-0 max-w-420px text-11px leading-relaxed text-muted">
              运维档案彻底删除后，会在这里保留一条不含密码和业务明细的删除凭证。
            </p>
          </div>
        </template>
      </NDataTable>
    </div>

    <footer v-if="pagination.itemCount" class="mt-12px flex shrink-0 justify-end">
      <NPagination v-bind="mobilePagination" />
    </footer>

    <OpsUnitsPurgeDetailDrawer v-model:visible="detailVisible" :record="activeRecord" />
  </div>
</template>
