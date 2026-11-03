import { h } from 'vue';
import { RouterLink } from 'vue-router';
import { NButton, NTag } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

export type WorklogSortField =
  | 'title'
  | 'work_date'
  | 'kind'
  | 'user_name'
  | 'project_name'
  | 'dept_name'
  | 'days';

interface ColumnActions {
  rowNumberOf: (rowIndex: number) => number;
  sortOrderOf: (field: WorklogSortField) => 'ascend' | 'descend' | false;
  onEdit: (row: Api.Worklog.Item) => void;
  onRemove: (row: Api.Worklog.Item) => void;
}

/** 工时明细列定义；序号跟随远程分页连续计算。 */
export function createWorklogColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Worklog.Item>[] {
  return [
    {
      type: 'selection',
      width: 44,
      fixed: 'left'
    },
    {
      title: '序号',
      key: 'index',
      width: 64,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) =>
        h('span', { class: 'text-12px tabular-nums text-muted' }, actions.rowNumberOf(index))
    },
    {
      title: '报工日期',
      key: 'work_date',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('work_date')
    },
    {
      title: '标题',
      key: 'title',
      minWidth: 260,
      ellipsis: { tooltip: true },
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('title'),
      render: row =>
        h('div', { class: 'min-w-0' }, [
          row.item_id
            ? h(
                RouterLink,
                { to: { name: 'item', params: { id: row.item_id } }, class: 'block truncate text-13px' },
                () => row.title
              )
            : h('span', { class: 'block truncate text-13px text-ink-soft' }, row.title),
          h('span', { class: 'mt-1px flex min-w-0 items-center gap-5px text-11px text-muted' }, [
            h(
              NTag,
              {
                size: 'tiny',
                type: row.item_id ? 'success' : 'default',
                bordered: false,
                class: 'shrink-0'
              },
              { default: () => (row.item_id ? '已关联' : '未关联') }
            ),
            row.item_code ? h('span', { class: 'shrink-0 tabular-nums' }, row.item_code) : null
          ])
        ])
    },
    {
      title: '工作内容',
      key: 'content',
      minWidth: 240,
      ellipsis: { tooltip: true },
      align: 'left',
      titleAlign: 'center',
      render: row =>
        row.content
          ? h('span', { class: 'block truncate text-12px text-ink-soft' }, row.content)
          : h('span', { class: 'text-muted' }, '-')
    },
    {
      title: '报工人',
      key: 'user_name',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('user_name'),
      render: row => row.user?.display_name ?? '未指派'
    },
    {
      title: '项目',
      key: 'project_name',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('project_name'),
      render: row => row.project_name || h('span', { class: 'text-muted' }, '未归类')
    },
    {
      title: '归属部门',
      key: 'dept_name',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('dept_name'),
      render: row => row.dept_name || h('span', { class: 'text-muted' }, '-')
    },
    {
      title: '人天',
      key: 'days',
      width: 80,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('days'),
      render: row => h('span', { class: 'font-600 tabular-nums' }, String(row.days))
    },
    {
      title: '类别',
      key: 'kind',
      width: 92,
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
      title: '说明',
      key: 'note',
      minWidth: 180,
      ellipsis: { tooltip: true },
      align: 'left',
      titleAlign: 'center',
      render: row => row.note || h('span', { class: 'text-muted' }, '-')
    },
    {
      title: '操作',
      key: 'actions',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h('div', { class: 'flex justify-center gap-4px' }, [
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
