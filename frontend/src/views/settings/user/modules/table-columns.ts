import { h } from 'vue';
import { NButton } from 'naive-ui';
import { USER_ROLES, labelOf } from '@/constants/business';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  isAdmin: boolean;
  isSelf: (row: Api.User.User) => boolean;
  onEdit: (row: Api.User.User) => void;
  onToggleActive: (row: Api.User.User) => void;
}

/** 成员列表列定义；角色和当前账号判断由页面注入。 */
export function createUserColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.User.User>[] {
  return [
    {
      title: '序号',
      key: 'index',
      width: 64,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) => index + 1
    },
    { title: '账号', key: 'username', minWidth: 140, align: 'left', titleAlign: 'center' },
    { title: '姓名', key: 'display_name', minWidth: 120, align: 'center', titleAlign: 'center' },
    {
      title: '角色',
      key: 'role',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      render: row => labelOf(USER_ROLES, row.role)
    },
    { title: '邮箱', key: 'email', minWidth: 180, align: 'left', titleAlign: 'center', render: row => row.email ?? '-' },
    {
      title: '状态',
      key: 'is_active',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: `rd px-8px text-12px leading-19px ${row.is_active ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'}`
          },
          row.is_active ? '启用' : '停用'
        )
    },
    ...(actions.isAdmin
      ? [
          {
            title: '操作',
            key: 'actions',
            width: 130,
            align: 'center' as const,
            titleAlign: 'center' as const,
            fixed: 'right' as const,
            render: (row: Api.User.User) =>
              h('div', { class: 'flex justify-center gap-4px' }, [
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
                    disabled: actions.isSelf(row),
                    title: actions.isSelf(row) ? '不能停用当前登录的账号' : row.is_active ? '停用' : '启用',
                    onClick: () => actions.onToggleActive(row)
                  },
                  { default: () => (row.is_active ? '停用' : '启用') }
                )
              ])
          }
        ]
      : [])
  ];
}
