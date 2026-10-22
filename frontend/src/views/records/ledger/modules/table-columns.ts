import { h } from 'vue';
import { NButton, NSelect } from 'naive-ui';
import { ITEM_STATUS_OPTIONS, ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';
import PriorityTag from '@/components/custom/priority-tag.vue';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { LedgerView } from '@/enum';

interface ColumnActions {
  quickView: LedgerView;
  /** 序号：远程分页要接着上一页往下数，所以由页面按分页算好传进来 */
  rowNumberOf: (rowIndex: number) => number;
  /** 当前列对应的排序方向；和工具栏的排序共用一个 sort 值，两处箭头不会打架 */
  sortOrderOf: (field: string) => 'ascend' | 'descend' | false;
  onOpen: (item: Api.Item.ListItem) => void;
  onChangeStatus: (item: Api.Item.ListItem, status: Api.Item.Status) => void;
  onEdit: (item: Api.Item.ListItem) => void;
  onRemove: (item: Api.Item.ListItem) => void;
  onRestore: (item: Api.Item.ListItem) => void;
}

/**
 * 台账表格的列定义。
 *
 * 对齐口径：表头与正文一律居中，只有「标题」靠左 —— 标题是句人话，
 * 长短不一，居中反而没有行首可对齐。
 */
export function createItemColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Item.ListItem>[] {
  return [
    {
      type: 'selection',
      width: 44,
      fixed: 'left',
      disabled: () => actions.quickView === LedgerView.Trash
    },
    {
      title: '序号',
      key: 'index',
      width: 64,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) => h('span', { class: 'text-12px tabular-nums text-muted' }, actions.rowNumberOf(index))
    },
    {
      title: '编号',
      key: 'code',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('id'),
      render: row => h('span', { class: 'font-mono text-12px tabular-nums text-muted' }, row.code)
    },
    {
      title: '标题',
      key: 'title',
      minWidth: 240,
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('title'),
      render: row =>
        h('div', { class: 'flex flex-wrap items-baseline gap-8px' }, [
          h(
            'button',
            {
              type: 'button',
              class: 'cursor-pointer bg-transparent p-0 text-left text-14px text-ink hover:text-primary',
              title: '查看详情',
              onClick: () => actions.onOpen(row)
            },
            row.title
          ),
          ...row.tags.map(tag => h('span', { class: 'text-12px', style: { color: tag.color } }, `#${tag.name}`))
        ])
    },
    {
      title: '类型',
      key: 'type',
      width: 88,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'text-12px', style: { color: colorOf(ITEM_TYPES, row.type) } },
          labelOf(ITEM_TYPES, row.type)
        )
    },
    {
      title: '状态',
      key: 'status',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NSelect, {
          value: row.status,
          size: 'small',
          options: ITEM_STATUS_OPTIONS,
          consistentMenuWidth: false,
          class: 'w-full',
          onClick: (event: MouseEvent) => event.stopPropagation(),
          'onUpdate:value': (value: Api.Item.Status) => actions.onChangeStatus(row, value)
        })
    },
    {
      title: '优先级',
      key: 'priority',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('priority'),
      render: row => h(PriorityTag, { priority: row.priority })
    },
    {
      title: '项目',
      key: 'project',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-muted' }, row.project?.name ?? '未归类')
    },
    {
      title: '归属部门',
      key: 'dept_name',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-muted' }, row.dept_name ?? '-')
    },
    {
      title: '负责人',
      key: 'assignee',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-muted' }, row.assignee?.display_name ?? '-')
    },
    {
      title: '截止',
      key: 'due_date',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('due_date'),
      render: row => {
        if (!row.due_date) return h('span', { class: 'text-12px text-muted' }, '-');

        return h(
          'span',
          { class: ['text-12px tabular-nums', isOverdue(row) ? 'font-500 text-danger' : 'text-ink-soft'] },
          formatDate(row.due_date)
        );
      }
    },
    {
      title: '操作',
      key: 'actions',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        actions.quickView === LedgerView.Trash
          ? h(
              NButton,
              {
                size: 'small',
                quaternary: true,
                onClick: (event: MouseEvent) => {
                  event.stopPropagation();
                  actions.onRestore(row);
                }
              },
              { default: () => '恢复' }
            )
          : h('div', { class: 'flex items-center justify-center gap-4px' }, [
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  title: '编辑',
                  onClick: (event: MouseEvent) => {
                    event.stopPropagation();
                    actions.onEdit(row);
                  }
                },
                { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
              ),
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  type: 'error',
                  title: '删除',
                  onClick: (event: MouseEvent) => {
                    event.stopPropagation();
                    actions.onRemove(row);
                  }
                },
                { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
              )
            ])
    }
  ];
}
