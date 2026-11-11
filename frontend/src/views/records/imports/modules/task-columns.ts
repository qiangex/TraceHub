import { h } from 'vue';
import { NButton, NTag } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { formatDateTime } from '@/utils/common';

interface ColumnActions {
  rowNumberOf: (rowIndex: number) => number;
  sortOrderOf: (field: ImportTaskSortField) => 'ascend' | 'descend' | false;
  onOpen: (task: Api.ImportTask.Task) => void;
}

export type ImportTaskSortField = 'document_title' | 'created_at';

const STATUS_TYPES: Record<
  Api.ImportTask.Status,
  'default' | 'info' | 'success' | 'warning' | 'error'
> = {
  queued: 'default',
  parsing: 'info',
  awaiting_confirmation: 'warning',
  committing: 'info',
  completed: 'success',
  failed: 'error'
};

const ACTION_LABELS: Record<Api.ImportTask.Status, string> = {
  queued: '查看进度',
  parsing: '查看进度',
  awaiting_confirmation: '核对草稿',
  committing: '查看进度',
  completed: '查看记录',
  failed: '查看原因'
};

function shortBatch(batchId: string) {
  return batchId.slice(-8);
}

export function createImportTaskColumns(
  actions: ColumnActions
): NaiveUI.TableColumn<Api.ImportTask.Task>[] {
  return [
    { type: 'selection', width: 42, fixed: 'left' },
    {
      title: '序号',
      key: 'index',
      width: 52,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) =>
        h('span', { class: 'text-11px tabular-nums text-muted' }, actions.rowNumberOf(index))
    },
    {
      title: '资料名称',
      key: 'document_title',
      minWidth: 220,
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('document_title'),
      render: row =>
        h(
          'button',
          {
            type: 'button',
            class:
              'block max-w-full cursor-pointer truncate bg-transparent p-0 text-left text-11px font-400 text-ink hover:text-primary',
            title: row.document_title,
            onClick: () => actions.onOpen(row)
          },
          row.document_title
        )
    },
    {
      title: '项目',
      key: 'project',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'block max-w-110px truncate text-11px text-muted',
            title: row.project?.name ?? '未归属项目'
          },
          row.project?.name ?? '未归属项目'
        )
    },
    {
      title: '发起人',
      key: 'requester',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'block max-w-86px truncate text-11px text-muted',
            title: row.requester?.display_name ?? '未知发起人'
          },
          row.requester?.display_name ?? '未知发起人'
        )
    },
    {
      title: '来源版本',
      key: 'version',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          NTag,
          { size: 'tiny', type: 'info', bordered: false, title: row.filename },
          { default: () => `V${row.version_no}` }
        )
    },
    {
      title: '状态',
      key: 'status',
      width: 118,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-4px' }, [
          h(
            NTag,
            { size: 'small', type: STATUS_TYPES[row.status], bordered: false },
            { default: () => row.display_status }
          ),
          row.status === 'failed' && row.error
            ? h(
                'span',
                { class: 'block max-w-108px truncate text-10px text-error', title: row.error },
                row.error
              )
            : row.warning_count
              ? h('span', { class: 'text-10px text-warn' }, `${row.warning_count} 条需确认`)
              : null
        ])
    },
    {
      title: '草稿 / 生成',
      key: 'counts',
      width: 112,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex items-center justify-center gap-5px text-11px tabular-nums' }, [
          h('span', { class: row.entry_count ? 'font-550 text-ink' : 'text-muted' }, row.entry_count),
          h('span', { class: 'text-muted' }, '/'),
          h(
            'span',
            { class: row.created_count ? 'font-600 text-success' : 'text-muted' },
            row.created_count
          )
        ])
    },
    {
      title: '批次',
      key: 'batch',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'rounded-4px bg-sunken px-6px py-2px font-mono text-10px text-muted',
            title: row.batch_id
          },
          shortBatch(row.batch_id)
        )
    },
    {
      title: '创建时间',
      key: 'created_at',
      width: 142,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('created_at'),
      render: row =>
        h('span', { class: 'text-11px tabular-nums text-muted' }, formatDateTime(row.created_at))
    },
    {
      title: '操作',
      key: 'actions',
      width: 106,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h(
          NButton,
          {
            size: 'small',
            quaternary: true,
            type: row.status === 'failed' ? 'error' : row.status === 'awaiting_confirmation' ? 'warning' : 'primary',
            onClick: () => actions.onOpen(row)
          },
          {
            icon: () =>
              h(SvgIcon, {
                icon:
                  row.status === 'failed'
                    ? 'mdi:alert-circle-outline'
                    : row.status === 'completed'
                      ? 'mdi:text-box-check-outline'
                      : row.status === 'awaiting_confirmation'
                        ? 'mdi:clipboard-check-outline'
                        : 'mdi:progress-clock'
              }),
            default: () => ACTION_LABELS[row.status]
          }
        )
    }
  ];
}
