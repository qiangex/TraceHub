import { h } from 'vue';
import { NButton, NSwitch, NTag } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  canEdit: boolean;
  canRemove: boolean;
  canAssignRole: boolean;
  hasSelection: boolean;
  isSelf: (row: Api.User.User) => boolean;
  isProtectedAdmin: (row: Api.User.User) => boolean;
  onEdit: (row: Api.User.User) => void;
  onRemove: (row: Api.User.User) => void;
  onToggleActive: (row: Api.User.User) => void;
  onAssignRole: (row: Api.User.User) => void;
}

/** 用户列表列定义：账号信息、部门、角色和启停状态集中展示，操作统一使用图标。 */
export function createUserColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.User.User>[] {
  const hasActions = actions.canEdit || actions.canRemove || actions.canAssignRole;

  return [
    ...(actions.hasSelection
      ? [
          {
            type: 'selection' as const,
            width: 44,
            align: 'center' as const,
            fixed: 'left' as const,
            disabled: (row: Api.User.User) =>
              actions.isSelf(row) || actions.isProtectedAdmin(row)
          }
        ]
      : []),
    {
      title: '用户',
      key: 'username',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'div',
          { class: 'flex min-w-0 flex-col items-center' },
          [
            h(
              'span',
              {
                class: 'block max-w-full truncate text-center font-500 text-ink',
                title: row.username
              },
              row.username
            ),
            row.phone_number
              ? h(
                  'span',
                  { class: 'mt-1px block max-w-full truncate text-center text-11px text-muted' },
                  row.phone_number
                )
              : null
          ]
        )
    },
    {
      title: '姓名',
      key: 'display_name',
      minWidth: 90,
      align: 'center',
      titleAlign: 'center',
      render: row => row.display_name || '-'
    },
    {
      title: '部门',
      key: 'dept_name',
      minWidth: 110,
      align: 'center',
      titleAlign: 'center',
      render: row => row.dept_name ?? '-'
    },
    {
      title: '状态',
      key: 'is_active',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(NSwitch, {
          size: 'small',
          value: row.is_active,
          disabled: actions.isSelf(row) || actions.isProtectedAdmin(row) || !actions.canEdit,
          'aria-label': actions.isProtectedAdmin(row)
            ? '系统管理员账号不能停用'
            : !actions.canEdit
            ? '没有用户修改权限'
            : actions.isSelf(row)
              ? '当前登录账号不能停用'
              : row.is_active
                ? '停用用户'
                : '启用用户',
          title: actions.isProtectedAdmin(row)
            ? '系统管理员账号不能停用'
            : !actions.canEdit
            ? '没有用户修改权限'
            : actions.isSelf(row)
              ? '不能停用当前登录的账号'
              : row.is_active
                ? '停用'
                : '启用',
          onUpdateValue: () => actions.onToggleActive(row)
        })
    },
    {
      title: '角色',
      key: 'roles',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        if (!row.roles.length) return '-';

        const visibleRoles = row.roles.slice(0, 2);
        return h(
          'div',
          { class: 'flex flex-wrap items-center justify-center gap-4px' },
          [
            ...visibleRoles.map(role =>
              h(
                NTag,
                {
                  key: role.id,
                  size: 'small',
                  bordered: false,
                  class: 'bg-primary-soft text-primary'
                },
                { default: () => role.role_name }
              )
            ),
            row.roles.length > visibleRoles.length
              ? h(
                  'span',
                  {
                    class: 'text-12px text-muted',
                    title: row.roles.map(role => role.role_name).join('、')
                  },
                  `+${row.roles.length - visibleRoles.length}`
                )
              : null
          ]
        );
      }
    },
    ...(hasActions
      ? [
          {
            title: '操作',
            key: 'actions',
            width: 140,
            align: 'center' as const,
            titleAlign: 'center' as const,
            fixed: 'right' as const,
            render: (row: Api.User.User) =>
              h('div', { class: 'flex justify-center gap-2px' }, [
                actions.canAssignRole
                  ? h(
                      NButton,
                      {
                        size: 'small',
                        quaternary: true,
                        title: '分配角色',
                        'aria-label': '分配角色',
                        onClick: () => actions.onAssignRole(row)
                      },
                      { icon: () => h(SvgIcon, { icon: 'mdi:account-key-outline' }) }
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
                        disabled: actions.isSelf(row) || actions.isProtectedAdmin(row),
                        title: actions.isProtectedAdmin(row)
                          ? '系统管理员账号不能删除'
                          : actions.isSelf(row)
                            ? '不能删除当前登录的账号'
                            : '删除',
                        'aria-label': actions.isProtectedAdmin(row)
                          ? '系统管理员账号不能删除'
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
