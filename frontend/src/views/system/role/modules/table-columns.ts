import { h } from 'vue';
import { NButton, NSwitch } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { isProtectedAdminRole } from '@/constants/rbac';
import { formatDateTime } from '@/utils/common';

interface ColumnActions {
  canEdit: boolean;
  canRemove: boolean;
  canAssign: boolean;
  canAssignUsers: boolean;
  hasSelection: boolean;
  onEdit: (row: Api.Role.Role) => void;
  onRemove: (row: Api.Role.Role) => void;
  onToggleStatus: (row: Api.Role.Role) => void;
  onAssignPermission: (row: Api.Role.Role) => void;
  onAssignUsers: (row: Api.Role.Role) => void;
}

/** 角色列表列定义：树形业务表不使用装饰图标，操作直接对应权限与用户分配。 */
export function createRoleColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Role.Role>[] {
  const hasActions = actions.canEdit || actions.canRemove || actions.canAssign || actions.canAssignUsers;

  return [
    ...(actions.hasSelection
      ? [
          {
            type: 'selection' as const,
            width: 44,
            align: 'center' as const,
            fixed: 'left' as const,
            disabled: (row: Api.Role.Role) => isProtectedAdminRole(row.role_key)
          }
        ]
      : []),
    {
      title: '角色名称',
      key: 'role_name',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'inline-block max-w-full truncate align-middle font-400 text-ink',
            style: 'font-weight: 400;',
            title: row.role_name
          },
          row.role_name
        )
    },
    {
      title: '权限字符',
      key: 'role_key',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.role_key)
    },
    {
      title: '显示顺序',
      key: 'role_sort',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums' }, row.role_sort)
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
          disabled: !actions.canEdit || isProtectedAdminRole(row.role_key),
          size: 'small',
          title: isProtectedAdminRole(row.role_key) ? '系统管理员角色不能停用' : undefined,
          'aria-label': isProtectedAdminRole(row.role_key)
            ? '系统管理员角色不能停用'
            : row.status === '0'
              ? '停用角色'
              : '启用角色',
          onUpdateValue: () => actions.onToggleStatus(row)
        })
    },
    {
      title: '创建时间',
      key: 'created_at',
      width: 160,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums' }, formatDateTime(row.created_at))
    },
    ...(hasActions
      ? [
          {
            title: '操作',
            key: 'actions',
            minWidth: 220,
            align: 'center' as const,
            titleAlign: 'center' as const,
            fixed: 'right' as const,
            render: (row: Api.Role.Role) =>
              h('div', { class: 'flex justify-center gap-2px' }, [
                actions.canAssign
                  ? h(
                      NButton,
                      {
                        size: 'small',
                        type: 'primary',
                        quaternary: true,
                        title: '分配权限',
                        'aria-label': '分配权限',
                        onClick: () => actions.onAssignPermission(row)
                      },
                      { icon: () => h(SvgIcon, { icon: 'mdi:shield-key-outline' }) }
                    )
                  : null,
                actions.canAssignUsers
                  ? h(
                      NButton,
                      {
                        size: 'small',
                        quaternary: true,
                        title: '分配用户',
                        'aria-label': '分配用户',
                        onClick: () => actions.onAssignUsers(row)
                      },
                      { icon: () => h(SvgIcon, { icon: 'mdi:account-group-outline' }) }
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
                        disabled: isProtectedAdminRole(row.role_key),
                        title: isProtectedAdminRole(row.role_key)
                          ? '系统管理员角色不能删除'
                          : '删除',
                        'aria-label': isProtectedAdminRole(row.role_key)
                          ? '系统管理员角色不能删除'
                          : '删除',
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
