<script setup lang="ts">
import { computed, h, onMounted, ref, watch } from 'vue';
import type { FlatResponseData } from '@sa/axios';
import { NPagination, NTag } from 'naive-ui';
import { fetchOpsPurgeRecords } from '@/service/api';
import { pageResultTransform, useNaivePaginatedTable } from '@/hooks/common/table';
import { formatDateTime } from '@/utils/common';
import OpsUnitsTableToolbar from './ops-units-table-toolbar.vue';

defineOptions({
  name: 'OpsUnitsPurgeTable'
});

const emit = defineEmits<{
  totalChange: [total: number];
}>();

type PurgeListResponse = FlatResponseData<unknown, Api.Common.PageResult<Api.Ops.PurgeRecord>>;
const density = ref<'small' | 'medium' | 'large'>('small');

const { columns, columnChecks, data, loading, pagination, mobilePagination, getData, getDataByPage } =
  useNaivePaginatedTable<PurgeListResponse, Api.Ops.PurgeRecord>({
  api: (): Promise<PurgeListResponse> =>
    fetchOpsPurgeRecords(pagination.page, pagination.pageSize),
  transform: pageResultTransform,
  immediate: false,
  columns: () => [
    {
      title: '凭证编号',
      key: 'certificate_no',
      width: 250,
      fixed: 'left',
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col gap-3px' }, [
          h('span', { class: 'font-mono text-11px text-ink-soft' }, row.certificate_no),
          h('span', { class: 'text-10px text-muted' }, `原单位 ID：${row.unit_id_snapshot}`)
        ])
    },
    {
      title: '已删除单位',
      key: 'unit',
      width: 250,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col gap-3px' }, [
          h('span', { class: 'text-12.5px font-600 text-ink' }, row.unit_name_snapshot),
          h('span', { class: 'font-mono text-10px text-muted' }, row.unit_code_snapshot)
        ])
    },
    {
      title: '申请人 / 审批人',
      key: 'people',
      width: 180,
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
          h('span', { class: 'text-ink-soft' }, row.requester_name ?? '-'),
          h(
            'span',
            { class: 'text-muted' },
            row.is_self_approved ? `${row.reviewer_name ?? '-'}（自审）` : (row.reviewer_name ?? '-')
          )
        ])
    },
    {
      title: '删除原因',
      key: 'reason',
      minWidth: 260,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('span', { class: 'line-clamp-2 text-12px leading-19px text-ink-soft', title: row.reason ?? '' }, row.reason ?? '-')
    },
    {
      title: '数据量',
      key: 'counts',
      width: 180,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-wrap justify-center gap-4px' }, [
          h(NTag, { size: 'tiny', bordered: false }, { default: () => `${row.server_count} 台服务器` }),
          h(NTag, { size: 'tiny', bordered: false }, { default: () => `${row.deployment_count} 套程序` }),
          h(NTag, { size: 'tiny', bordered: false }, { default: () => `${row.database_count} 个库` }),
          h(NTag, { size: 'tiny', bordered: false }, { default: () => `${row.attachment_count} 个附件` })
        ])
    },
    {
      title: '执行人 / 时间',
      key: 'purged',
      width: 170,
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-3px text-11.5px' }, [
          h('span', { class: 'text-ink-soft' }, row.purged_by_name),
          h('span', { class: 'text-muted' }, formatDateTime(row.purged_at))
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
  </div>
</template>
