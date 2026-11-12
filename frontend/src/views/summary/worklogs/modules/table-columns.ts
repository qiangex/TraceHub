import { h } from 'vue';
import { RouterLink } from 'vue-router';
import { NButton, NTag } from 'naive-ui';
import { formatDateTimeSeconds, formatWorklogTime } from '@/utils/common';
import SvgIcon from '@/components/common/svg-icon.vue';

export type WorklogSortField = 'title' | 'work_date' | 'kind' | 'user_name' | 'project_name' | 'dept_name' | 'days';

interface ColumnActions {
  rowNumberOf: (rowIndex: number) => number;
  sortOrderOf: (field: WorklogSortField) => 'ascend' | 'descend' | false;
  onEdit: (row: Api.Worklog.ListItem) => void;
  onRemove: (row: Api.Worklog.ListItem) => void;
}

/** 工时明细列定义；标题和工作内容合并，避免横向列数过多。 */
export function createWorklogColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Worklog.ListItem>[] {
  return [
    {
      type: 'selection',
      width: 42,
      fixed: 'left'
    },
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
      title: '日期',
      key: 'work_date',
      width: 150,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('work_date'),
      render: row =>
        h(
          'span',
          { class: 'worklog-date', title: `录入时间 ${formatDateTimeSeconds(row.created_at)}` },
          formatWorklogTime(row.work_date, row.created_at)
        )
    },
    {
      title: '工作事项',
      key: 'title',
      minWidth: 320,
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('title'),
      render: row => {
        const title = row.item_id
          ? h(
              RouterLink,
              {
                to: { name: 'ledger_item', params: { id: row.item_id } },
                class: 'worklog-item__title worklog-item__title--link'
              },
              () => row.title
            )
          : h('span', { class: 'worklog-item__title', title: row.title }, row.title);

        const content = row.content?.trim();
        const hasDistinctContent = Boolean(content && content !== row.title.trim());

        return h('div', { class: 'worklog-item' }, [
          h('div', { class: 'worklog-item__line' }, [
            title,
            h(
              NTag,
              {
                size: 'tiny',
                type: row.item_id ? 'success' : 'default',
                bordered: false,
                class: 'worklog-item__link-tag'
              },
              { default: () => (row.item_id ? '已关联' : '未关联') }
            ),
            row.note
              ? h(
                  'span',
                  { class: 'worklog-item__note', title: row.note },
                  h(SvgIcon, { icon: 'mdi:note-text-outline' })
                )
              : null
          ]),
          hasDistinctContent ? h('div', { class: 'worklog-item__content', title: content }, content) : null,
          row.item_code ? h('div', { class: 'worklog-item__code' }, row.item_code) : null
        ]);
      }
    },
    {
      title: '报工人',
      key: 'user_name',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('user_name'),
      render: row => row.user?.display_name ?? '未指派'
    },
    {
      title: '项目',
      key: 'project_name',
      width: 124,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('project_name'),
      render: row => row.project_name || h('span', { class: 'text-muted' }, '未归类')
    },
    {
      title: '人天',
      key: 'days',
      width: 72,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('days'),
      render: row =>
        h(
          'span',
          {
            class: [
              'inline-flex h-24px min-w-36px items-center justify-center rd-full px-8px text-12px font-600 tabular-nums',
              'bg-primary-50 text-primary'
            ]
          },
          String(row.days)
        )
    },
    {
      title: '类别',
      key: 'kind',
      width: 88,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('kind'),
      render: row =>
        h(
          NTag,
          { size: 'tiny', type: row.kind === 'adjust' ? 'warning' : 'success', bordered: false },
          { default: () => (row.kind === 'adjust' ? '事后调整' : '实际报工') }
        )
    },
    {
      title: '操作',
      key: 'actions',
      width: 92,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h('div', { class: 'flex justify-center gap-2px' }, [
          h(
            NButton,
            {
              size: 'small',
              quaternary: true,
              type: 'primary',
              title: '修改',
              onClick: () => actions.onEdit(row)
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
              onClick: () => actions.onRemove(row)
            },
            { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
          )
        ])
    }
  ];
}
