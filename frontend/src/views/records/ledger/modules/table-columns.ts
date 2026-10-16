import { h } from 'vue';
import { NButton, NSelect } from 'naive-ui';
import { ITEM_STATUSES, ITEM_TYPES, colorOf, labelOf } from '@/constants/business';
import { formatDate } from '@/utils/common';
import { isOverdue } from '@/utils/item';
import PriorityTag from '@/components/custom/priority-tag.vue';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { LedgerView } from '@/enum';

interface ColumnActions {
  quickView: LedgerView;
  onChangeStatus: (item: Api.Item.ListItem, status: Api.Item.Status) => void;
  onEdit: (item: Api.Item.ListItem) => void;
  onRemove: (item: Api.Item.ListItem) => void;
  onRestore: (item: Api.Item.ListItem) => void;
}

/**
 * 台账表格的列定义。
 *
 * 列比较多，单独放一个文件，避免页面组件被列定义占掉大半篇幅。
 */
export function createItemColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Item.ListItem>[] {
  const statusOptions = ITEM_STATUSES.map(entry => ({ label: entry.label, value: entry.value }));

  return [
    {
      type: 'selection',
      width: 44,
      disabled: () => actions.quickView === LedgerView.Trash
    },
    {
      title: '编号',
      key: 'code',
      width: 80,
      render: row => h('span', { class: 'font-mono text-12px tabular-nums text-muted' }, row.code)
    },
    {
      title: '标题',
      key: 'title',
      minWidth: 190,
      render: row =>
        h('div', { class: 'flex flex-wrap items-baseline gap-8px' }, [
          h('span', { class: 'text-14px' }, row.title),
          ...row.tags.map(tag => h('span', { class: 'text-12px', style: { color: tag.color } }, `#${tag.name}`))
        ])
    },
    {
      title: '类型',
      key: 'type',
      width: 88,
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
      width: 104,
      render: row =>
        h(NSelect, {
          value: row.status,
          size: 'small',
          options: statusOptions,
          consistentMenuWidth: false,
          class: 'w-104px',
          onClick: (event: MouseEvent) => event.stopPropagation(),
          'onUpdate:value': (value: Api.Item.Status) => actions.onChangeStatus(row, value)
        })
    },
    {
      title: '优先级',
      key: 'priority',
      width: 72,
      render: row => h(PriorityTag, { priority: row.priority })
    },
    {
      title: '项目',
      key: 'project',
      width: 110,
      render: row => h('span', { class: 'text-12px text-muted' }, row.project?.name ?? '未归类')
    },
    {
      title: '负责人',
      key: 'assignee',
      width: 84,
      render: row => h('span', { class: 'text-12px text-muted' }, row.assignee?.display_name ?? '-')
    },
    {
      title: '截止',
      key: 'due_date',
      width: 96,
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
      width: 84,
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
          : h('div', { class: 'flex items-center gap-4px' }, [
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
