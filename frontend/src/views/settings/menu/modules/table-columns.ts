import { h } from 'vue';
import { NButton } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  onAddChild: (row: Api.Menu.Node) => void;
  onEdit: (row: Api.Menu.Node) => void;
  onRemove: (row: Api.Menu.Node) => void;
}

const typeLabels: Record<Api.Menu.MenuType, string> = {
  M: '目录',
  C: '页面',
  F: '按钮'
};

const typeClasses: Record<Api.Menu.MenuType, string> = {
  M: 'bg-primary-soft text-primary',
  C: 'bg-ok-soft text-ok',
  F: 'bg-warn-soft text-warn'
};

/** 菜单树表格列定义。 */
export function createMenuColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Menu.Node>[] {
  return [
    {
      title: '菜单名称',
      key: 'menu_name',
      minWidth: 220,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex items-center gap-8px' }, [
          h(SvgIcon, { icon: row.icon || 'mdi:menu', class: 'text-primary' }),
          h('span', { class: 'font-500 text-ink' }, row.menu_name)
        ])
    },
    {
      title: '类型',
      key: 'menu_type',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: `rd-999px px-8px text-12px leading-19px ${typeClasses[row.menu_type]}` },
          typeLabels[row.menu_type]
        )
    },
    {
      title: '路由名',
      key: 'route_name',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      render: row => row.route_name || '-'
    },
    {
      title: '路由地址',
      key: 'path',
      minWidth: 170,
      align: 'left',
      titleAlign: 'center',
      render: row => row.path || '-'
    },
    {
      title: '权限标识',
      key: 'perms',
      minWidth: 170,
      align: 'left',
      titleAlign: 'center',
      render: row => row.perms || '-'
    },
    {
      title: '排序',
      key: 'order_num',
      width: 90,
      align: 'center',
      titleAlign: 'center'
    },
    {
      title: '显示',
      key: 'visible',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row => (row.visible === '0' ? '显示' : '隐藏')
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
            {
              size: 'small',
              quaternary: true,
              disabled: row.menu_type === 'F',
              title: row.menu_type === 'F' ? '按钮不能添加子项' : '新增子项',
              onClick: () => actions.onAddChild(row)
            },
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
              disabled: row.is_builtin,
              title: row.is_builtin ? '内置菜单不能删除' : '删除',
              onClick: () => actions.onRemove(row)
            },
            { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
          )
        ])
    }
  ];
}
