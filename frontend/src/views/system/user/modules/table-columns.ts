import { h } from 'vue';
import { NButton, NSwitch } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { formatDateTime } from '@/utils/common';

interface ColumnActions {
  isSelf: (row: Api.User.User) => boolean;
  onEdit: (row: Api.User.User) => void;
  onRemove: (row: Api.User.User) => void;
  onToggleActive: (row: Api.User.User) => void;
  onAssignRole: (row: Api.User.User) => void;
}

/** 用户列表列定义：参考 plus-ui 用户管理，勾选列 + 状态开关 + 创建时间。 */
export function createUserColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.User.User>[] {
  return [
    {
      type: 'selection',
      width: 44,
      fixed: 'left',
      disabled: row => actions.isSelf(row)
    },
    {
      title: '用户名称',
      key: 'username',
      minWidth: 130,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'cursor-pointer text-primary hover:underline', onClick: () => actions.onEdit(row) },
          row.username
        )
    },
    {
      title: '用户昵称',
      key: 'display_name',
      minWidth: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => row.display_name || '-'
    },
    {
      title: '部门',
      key: 'dept_name',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      render: row => row.dept_name ?? '-'
    },
    {
      title: '手机号码',
      key: 'phone_number',
      minWidth: 130,
      align: 'center',
      titleAlign: 'center',
      render: row => row.phone_number || '-'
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
          disabled: actions.isSelf(row),
          title: actions.isSelf(row)
            ? '不能停用当前登录的账号'
            : row.is_active
              ? '停用'
              : '启用',
          onUpdateValue: () => actions.onToggleActive(row)
        })
    },
    {
      title: '创建时间',
      key: 'created_at',
      minWidth: 170,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums' }, formatDateTime(row.created_at))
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
              title: '分配角色',
              onClick: () => actions.onAssignRole(row)
            },
            { icon: () => h(SvgIcon, { icon: 'mdi:account-key-outline' }) }
          ),
          h(
            NButton,
            {
              size: 'small',
              quaternary: true,
              title: '编辑',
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
              disabled: actions.isSelf(row),
              title: actions.isSelf(row) ? '不能删除当前登录的账号' : '删除',
              onClick: () => actions.onRemove(row)
            },
            { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
          )
        ])
    }
  ];
}
