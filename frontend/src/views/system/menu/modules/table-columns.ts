import { h } from 'vue';
import { NButton, NSwitch } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  canAdd: boolean;
  canEdit: boolean;
  canRemove: boolean;
  onAddChild: (row: Api.Menu.Node) => void;
  onEdit: (row: Api.Menu.Node) => void;
  onRemove: (row: Api.Menu.Node) => void;
  onToggleStatus: (row: Api.Menu.Node) => void;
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

const iconClasses: Record<Api.Menu.MenuType, string> = {
  M: 'text-primary',
  C: 'text-ok',
  F: 'text-warn'
};

const fallbackIcons: Record<Api.Menu.MenuType, string> = {
  M: 'mdi:folder-outline',
  C: 'mdi:file-document-outline',
  F: 'mdi:gesture-tap-button'
};

/** 菜单树表格列定义：菜单名称与树的展开入口保持同一行，状态用开关快速启停。 */
export function createMenuColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Menu.Node>[] {
  const hasActions = actions.canAdd || actions.canEdit || actions.canRemove;

  return [
    {
      title: '菜单名称',
      key: 'menu_name',
      minWidth: 220,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'inline-flex min-w-0 max-w-[calc(100%-24px)] items-center gap-8px align-middle' },
          [
            h(SvgIcon, {
              icon: row.icon || fallbackIcons[row.menu_type],
              class: `shrink-0 text-16px ${iconClasses[row.menu_type]}`,
              'aria-hidden': true
            }),
            h(
              'span',
              {
                class:
                  row.parent_id === null
                    ? 'min-w-0 truncate font-600 text-ink'
                    : 'min-w-0 truncate font-500 text-ink',
                title: row.menu_name
              },
              row.menu_name
            )
          ]
        )
    },
    {
      title: '类型',
      key: 'menu_type',
      width: 100,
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
      title: '排序',
      key: 'order_num',
      width: 100,
      align: 'center',
      titleAlign: 'center'
    },
    {
      title: '访问路径',
      key: 'route_info',
      width: 180,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'block truncate font-mono text-12px text-ink',
            title: [row.path, row.component].filter(Boolean).join('\n')
          },
          row.path || '-'
        )
    },
    {
      title: '权限标识',
      key: 'perms',
      width: 180,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.perms || '-')
    },
    {
      title: '状态',
      key: 'status',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NSwitch, {
          value: row.status === '0',
          disabled: !actions.canEdit,
          size: 'small',
          'aria-label': !actions.canEdit ? '没有菜单修改权限' : row.status === '0' ? '停用菜单' : '启用菜单',
          onUpdateValue: () => actions.onToggleStatus(row)
        })
    },
    ...(hasActions
      ? [
          {
            title: '操作',
            key: 'actions',
            minWidth: 160,
            align: 'center' as const,
            titleAlign: 'center' as const,
            fixed: 'right' as const,
            render: (row: Api.Menu.Node) =>
              h('div', { class: 'flex justify-center gap-2px' }, [
                actions.canAdd
                  ? h(
                      NButton,
                      {
                        size: 'small',
                        quaternary: true,
                        disabled: row.menu_type === 'F',
                        title: row.menu_type === 'F' ? '按钮不能添加子项' : '新增子项',
                        'aria-label': '新增子项',
                        onClick: () => actions.onAddChild(row)
                      },
                      { icon: () => h(SvgIcon, { icon: 'mdi:plus' }) }
                    )
                  : null,
                actions.canEdit
                  ? h(
                      NButton,
                      {
                        size: 'small',
                        quaternary: true,
                        title: '编辑',
                        'aria-label': '编辑',
                        onClick: () => actions.onEdit(row)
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
                        'aria-label': '删除',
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
