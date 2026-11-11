import { h } from 'vue';
import { NButton, NTag } from 'naive-ui';
import { formatDateTime } from '@/utils/common';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  canAdd: boolean;
  canEdit: boolean;
  canRemove: boolean;
  onAddChild: (row: Api.Dept.Node) => void;
  onEdit: (row: Api.Dept.Node) => void;
  onRemove: (row: Api.Dept.Node) => void;
}

/** 部门树表格列定义：参考 plus-ui 部门管理，状态以文本标签展示，修改状态走编辑弹窗。 */
export function createDeptColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Dept.Node>[] {
  const hasActions = actions.canAdd || actions.canEdit || actions.canRemove;

  return [
    {
      title: '部门名称',
      key: 'dept_name',
      minWidth: 240,
      align: 'left',
      titleAlign: 'left',
      render: row =>
        // 必须是行内元素，Naive UI 的树形缩进和展开箭头才会与名称保持在同一行。
        h(
          'span',
          {
            class:
              row.parent_id === null
                ? 'inline-block max-w-full truncate align-middle font-600 text-ink'
                : 'inline-block max-w-full truncate align-middle font-500 text-ink',
            title: row.dept_name
          },
          row.dept_name
        )
    },
    {
      title: '负责人',
      key: 'leader_name',
      minWidth: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => row.leader_name || '-'
    },
    {
      title: '排序',
      key: 'order_num',
      width: 90,
      align: 'center',
      titleAlign: 'center'
    },
    {
      title: '状态',
      key: 'status',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          NTag,
          { size: 'small', bordered: false, type: row.status === '0' ? 'success' : 'error' },
          { default: () => (row.status === '0' ? '正常' : '停用') }
        )
    },
    {
      title: '创建时间',
      key: 'created_at',
      minWidth: 170,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums' }, formatDateTime(row.created_at))
    },
    ...(hasActions
      ? [
          {
            title: '操作',
            key: 'actions',
            width: 132,
            align: 'center' as const,
            titleAlign: 'center' as const,
            fixed: 'right' as const,
            render: (row: Api.Dept.Node) =>
              h('div', { class: 'flex justify-center gap-2px' }, [
                actions.canAdd
                  ? h(
                      NButton,
                      { size: 'small', quaternary: true, title: '新增子部门', onClick: () => actions.onAddChild(row) },
                      { icon: () => h(SvgIcon, { icon: 'mdi:plus' }) }
                    )
                  : null,
                actions.canEdit
                  ? h(
                      NButton,
                      { size: 'small', quaternary: true, title: '编辑', onClick: () => actions.onEdit(row) },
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
                        onClick: () => actions.onRemove(row)
                      },
                      { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
                    )
                  : null
              ])
          }
        ]
      : [])
  ];
}
