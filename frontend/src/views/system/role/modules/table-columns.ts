import { h } from 'vue';
import { NDropdown, NSwitch } from 'naive-ui';
import type { DropdownOption } from 'naive-ui';
import { isProtectedAdminRole } from '@/constants/rbac';
import { formatDateTime } from '@/utils/common';
import SvgIcon from '@/components/common/svg-icon.vue';
import { renderTableAction, renderTableActions } from '@/components/common/table-action';

interface ColumnActions {
  canEdit: boolean;
  canRemove: boolean;
  canAssign: boolean;
  canAssignUsers: boolean;
  hasSelection: boolean;
  onEdit: (row: Api.Role.ListItem) => void;
  onRemove: (row: Api.Role.ListItem) => void;
  onToggleStatus: (row: Api.Role.ListItem) => void;
  onAssignPermission: (row: Api.Role.ListItem) => void;
  onAssignUsers: (row: Api.Role.ListItem) => void;
}

/** 角色列表列定义：树形业务表不使用装饰图标，操作按钮保持统一。 */
export function createRoleColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Role.ListItem>[] {
  const hasActions = actions.canEdit || actions.canRemove || actions.canAssign || actions.canAssignUsers;

  return [
    ...(actions.hasSelection
      ? [
          {
            type: 'selection' as const,
            width: 44,
            align: 'center' as const,
            fixed: 'left' as const,
            disabled: (row: Api.Role.ListItem) => isProtectedAdminRole(row.role_key)
          }
        ]
      : []),
    {
      title: '角色名称',
      key: 'role_name',
      minWidth: 150,
      align: 'left',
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
            width: 190,
            align: 'center' as const,
            titleAlign: 'center' as const,
            fixed: 'right' as const,
            render: (row: Api.Role.ListItem) => {
              const moreOptions: DropdownOption[] = [];
              if (actions.canEdit) {
                moreOptions.push({
                  label: '编辑',
                  key: 'edit',
                  icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' })
                });
              }
              if (actions.canRemove) {
                moreOptions.push({
                  label: '删除',
                  key: 'remove',
                  icon: () => h(SvgIcon, { icon: 'mdi:delete-outline' }),
                  disabled: isProtectedAdminRole(row.role_key),
                  props: { class: 'text-danger' }
                });
              }

              return renderTableActions([
                actions.canAssign
                  ? renderTableAction({
                      label: '权限',
                      icon: 'mdi:shield-key-outline',
                      type: 'primary',
                      title: '分配权限',
                      onClick: () => actions.onAssignPermission(row)
                    })
                  : null,
                actions.canAssignUsers
                  ? renderTableAction({
                      label: '用户',
                      icon: 'mdi:account-group-outline',
                      title: '分配用户',
                      onClick: () => actions.onAssignUsers(row)
                    })
                  : null,
                moreOptions.length
                  ? h(
                      NDropdown,
                      {
                        trigger: 'click',
                        options: moreOptions,
                        onSelect: (key: string | number) => {
                          if (key === 'edit') actions.onEdit(row);
                          if (key === 'remove') actions.onRemove(row);
                        }
                      },
                      {
                        default: () =>
                          renderTableAction({
                            label: '更多',
                            icon: 'mdi:dots-horizontal',
                            title: '更多角色操作'
                          })
                      }
                    )
                  : null
              ]);
            }
          }
        ]
      : [])
  ];
}
