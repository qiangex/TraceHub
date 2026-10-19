import { h } from 'vue';
import { NButton } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  onAddChild: (row: Api.Dept.Node) => void;
  onEdit: (row: Api.Dept.Node) => void;
  onRemove: (row: Api.Dept.Node) => void;
}

/** 部门树表格列定义。 */
export function createDeptColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Dept.Node>[] {
  return [
    {
      title: '部门名称',
      key: 'dept_name',
      minWidth: 240,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex items-center gap-8px' }, [
          h(SvgIcon, {
            icon: row.children.length ? 'mdi:office-building-marker-outline' : 'mdi:office-building-outline',
            class: 'text-primary'
          }),
          h('span', { class: 'font-500 text-ink' }, row.dept_name)
        ])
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
      title: '联系电话',
      key: 'phone_number',
      minWidth: 140,
      align: 'center',
      titleAlign: 'center',
      render: row => row.phone_number || '-'
    },
    {
      title: '邮箱',
      key: 'email',
      minWidth: 190,
      align: 'left',
      titleAlign: 'center',
      render: row => row.email || '-'
    },
    {
      title: '用户数',
      key: 'user_count',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums' }, row.user_count)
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
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: `rd-999px px-8px text-12px leading-19px ${
              row.status === '0' ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'
            }`
          },
          row.status === '0' ? '正常' : '停用'
        )
    },
    {
      title: '操作',
      key: 'actions',
      width: 132,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h('div', { class: 'flex justify-center gap-2px' }, [
          h(
            NButton,
            { size: 'small', quaternary: true, title: '新增子部门', onClick: () => actions.onAddChild(row) },
            { icon: () => h(SvgIcon, { icon: 'mdi:plus-box-outline' }) }
          ),
          h(
            NButton,
            { size: 'small', quaternary: true, title: '编辑', onClick: () => actions.onEdit(row) },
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
