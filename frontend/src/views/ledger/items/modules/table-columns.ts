import { h } from 'vue';
import { NButton, NSelect, NTag } from 'naive-ui';
import { ITEM_STATUS_OPTIONS, ITEM_TYPES } from '@/constants/item';
import { colorOf, labelOf } from '@/utils/option';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';
import PriorityTag from '@/components/custom/priority-tag.vue';
import StatusTag from '@/components/custom/status-tag.vue';
import SvgIcon from '@/components/common/svg-icon.vue';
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
  canEdit: boolean;
  canRemove: boolean;
  canSelect: boolean;
}

/**
 * 台账表格的列定义。
 *
 * 标题列合并编号、类型和标签，减少横向列数；序号、标题冻结在左侧，
 * 操作列冻结在右侧，中段只保留状态推进真正需要的字段。
 */
export function createItemColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Item.ListItem>[] {
  const selectionColumn: NaiveUI.TableColumn<Api.Item.ListItem>[] =
    actions.canSelect ? [{ type: 'selection', width: 42, fixed: 'left' }] : [];

  return [
    ...selectionColumn,
    {
      title: '序号',
      key: 'index',
      width: 52,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) => h('span', { class: 'text-11px tabular-nums text-muted' }, actions.rowNumberOf(index))
    },
    {
      title: '记录',
      key: 'title',
      width: 360,
      align: 'left',
      titleAlign: 'center',
      fixed: 'left',
      sorter: true,
      sortOrder: actions.sortOrderOf('title'),
      render: row => {
        const typeColor = colorOf(ITEM_TYPES, row.type);
        const tags = row.tags.slice(0, 2);
        const extraTags = row.tags.length - tags.length;

        return h('div', { class: 'flex min-w-0 flex-col gap-3px' }, [
          h('div', { class: 'flex min-w-0 items-center gap-7px' }, [
            h(
              NTag,
              {
                size: 'tiny',
                bordered: false,
                color: {
                  color: `color-mix(in srgb, ${typeColor} 8%, transparent)`,
                  textColor: typeColor
                }
              },
              { default: () => labelOf(ITEM_TYPES, row.type) }
            ),
            h(
              'button',
              {
                type: 'button',
                class:
                  'min-w-0 cursor-pointer truncate border-0 bg-transparent p-0 text-left text-13.5px font-600 leading-1.45 text-ink hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary',
                title: row.title,
                onClick: () => actions.onOpen(row)
              },
              row.title
            )
          ]),
          h(
            'div',
            {
              class: 'flex min-w-0 items-center gap-5px overflow-hidden text-10px leading-17px text-muted'
            },
            [
              h(
                'span',
                {
                  class: 'shrink-0 font-mono text-9.5px tracking-wide tabular-nums'
                },
                row.code
              ),
              ...tags.map(tag =>
                h(
                  NTag,
                  {
                    size: 'tiny',
                    round: true,
                    bordered: false,
                    color: {
                      color: `color-mix(in srgb, ${tag.color} 8%, transparent)`,
                      textColor: tag.color
                    }
                  },
                  { default: () => tag.name }
                )
              ),
              extraTags > 0 ? h('span', { class: 'shrink-0' }, `+${extraTags}`) : null
            ]
          )
        ]);
      }
    },
    {
      title: '状态',
      key: 'status',
      width: 108,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        if (!actions.canEdit || actions.quickView === LedgerView.Trash) {
          return h(StatusTag, { status: row.status });
        }

        return h(NSelect, {
          value: row.status,
          size: 'small',
          options: ITEM_STATUS_OPTIONS,
          consistentMenuWidth: false,
          style: { width: '92px' },
          onClick: (event: MouseEvent) => event.stopPropagation(),
          'onUpdate:value': (value: Api.Item.Status) => actions.onChangeStatus(row, value)
        });
      }
    },
    {
      title: '优先级',
      key: 'priority',
      width: 88,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('priority'),
      render: row => h(PriorityTag, { priority: row.priority })
    },
    {
      title: '项目',
      key: 'project',
      width: 132,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-ink-soft' }, row.project?.name ?? '未归类')
    },
    {
      title: '负责人',
      key: 'assignee',
      width: 102,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'text-12px text-ink-soft' }, row.assignee?.display_name ?? '未指派')
    },
    {
      title: '截止',
      key: 'due_date',
      width: 102,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('due_date'),
      render: row => {
        if (!row.due_date) return h('span', { class: 'text-12px text-muted' }, '-');

        return h(
          'span',
          {
            class: ['text-12px tabular-nums', isOverdue(row) ? 'font-600 text-danger' : 'text-ink-soft']
          },
          formatDate(row.due_date)
        );
      }
    },
    {
      title: '操作',
      key: 'actions',
      width: 92,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row => {
        if (actions.quickView === LedgerView.Trash) {
          return actions.canEdit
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
            : h('span', { class: 'text-12px text-muted' }, '-');
        }

        return h('div', { class: 'flex items-center justify-center gap-2px' }, [
          actions.canEdit
            ? h(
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
              )
            : null,
          actions.canRemove
            ? h(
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
            : null
        ]);
      }
    }
  ];
}
