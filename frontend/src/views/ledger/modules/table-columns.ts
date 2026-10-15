import type { DataTableColumns } from 'naive-ui'
import { NButton, NSelect } from 'naive-ui'
import { h } from 'vue'
import { Pencil, Trash2 } from 'lucide-vue-next'

import PriorityTag from '@/components/custom/priority-tag/index.vue'
import { ITEM_STATUSES, ITEM_TYPES } from '@/constants'
import { LedgerView } from '@/enum'
import type { Item, ItemStatus } from '@/typings/api'
import { formatDate } from '@/utils/common'
import { isOverdue } from '@/utils/item'

interface ColumnActions {
  quickView: LedgerView
  onChangeStatus: (item: Item, status: ItemStatus) => void
  onEdit: (item: Item) => void
  onRemove: (item: Item) => void
  onRestore: (item: Item) => void
}

/**
 * 台账表格的列定义。
 *
 * 列比较多，单独放一个文件，避免页面组件被列定义占掉大半篇幅。
 */
export function createItemColumns(actions: ColumnActions): DataTableColumns<Item> {
  const statusOptions = ITEM_STATUSES.map((entry) => ({ label: entry.label, value: entry.value }))

  return [
    {
      type: 'selection',
      width: 44,
      disabled: () => actions.quickView === LedgerView.Trash,
    },
    {
      title: '编号',
      key: 'code',
      width: 76,
      render: (row) => h('span', { class: 'font-mono text-xs text-muted tabular' }, row.code),
    },
    {
      title: '标题',
      key: 'title',
      minWidth: 190,
      render: (row) =>
        h('div', { class: 'flex flex-wrap items-baseline gap-2' }, [
          h('span', { class: 'text-sm' }, row.title),
          ...row.tags.map((tag) => h('span', { class: 'text-xs', style: { color: tag.color } }, `#${tag.name}`)),
        ]),
    },
    {
      title: '类型',
      key: 'type',
      width: 84,
      render: (row) => {
        const entry = ITEM_TYPES.find((item) => item.value === row.type)
        return h('span', { class: 'text-xs', style: { color: entry?.color } }, entry?.label)
      },
    },
    {
      title: '状态',
      key: 'status',
      width: 104,
      render: (row) =>
        h(NSelect, {
          value: row.status,
          size: 'small',
          options: statusOptions,
          consistentMenuWidth: false,
          style: { width: '104px' },
          onClick: (event: MouseEvent) => event.stopPropagation(),
          'onUpdate:value': (value: ItemStatus) => actions.onChangeStatus(row, value),
        }),
    },
    {
      title: '优先级',
      key: 'priority',
      width: 72,
      render: (row) => h(PriorityTag, { priority: row.priority }),
    },
    {
      title: '项目',
      key: 'project',
      width: 108,
      render: (row) => h('span', { class: 'text-xs text-muted' }, row.project?.name ?? '未归类'),
    },
    {
      title: '负责人',
      key: 'assignee',
      width: 80,
      render: (row) => h('span', { class: 'text-xs text-muted' }, row.assignee?.display_name ?? '-'),
    },
    {
      title: '截止',
      key: 'due_date',
      width: 92,
      render: (row) => {
        if (!row.due_date) return h('span', { class: 'text-xs text-muted' }, '-')
        return h(
          'span',
          { class: ['text-xs tabular', isOverdue(row) ? 'font-medium text-danger' : 'text-ink-soft'] },
          formatDate(row.due_date),
        )
      },
    },
    {
      title: '操作',
      key: 'actions',
      width: 76,
      fixed: 'right',
      render: (row) =>
        actions.quickView === LedgerView.Trash
          ? h(
              NButton,
              {
                size: 'small',
                quaternary: true,
                onClick: (event: MouseEvent) => {
                  event.stopPropagation()
                  actions.onRestore(row)
                },
              },
              { default: () => '恢复' },
            )
          : h('div', { class: 'flex items-center gap-1' }, [
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  onClick: (event: MouseEvent) => {
                    event.stopPropagation()
                    actions.onEdit(row)
                  },
                },
                { icon: () => h(Pencil, { size: 14 }) },
              ),
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  type: 'error',
                  onClick: (event: MouseEvent) => {
                    event.stopPropagation()
                    actions.onRemove(row)
                  },
                },
                { icon: () => h(Trash2, { size: 14 }) },
              ),
            ]),
    },
  ]
}
