import { h } from 'vue';
import { NButton } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  rowNumberOf: (rowIndex: number) => number;
  sortOrderOf: (key: SortKey) => 'ascend' | 'descend' | false;
  isSelf: (row: Api.User.User) => boolean;
  onEdit: (row: Api.User.User) => void;
  onRemove: (row: Api.User.User) => void;
  onToggleActive: (row: Api.User.User) => void;
}

type SortKey = 'username' | 'display_name' | 'dept_name' | 'is_active' | 'login_date';

/** 用户列表列定义；排序、序号与操作回调由页面注入。 */
export function createUserColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.User.User>[] {
  return [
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
      title: '账号',
      key: 'username',
      minWidth: 130,
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('username')
    },
    {
      title: '姓名',
      key: 'display_name',
      minWidth: 120,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('display_name')
    },
    {
      title: '部门',
      key: 'dept_name',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('dept_name'),
      render: row => row.dept_name ?? '-'
    },
    {
      title: '角色',
      key: 'roles',
      minWidth: 170,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'div',
          { class: 'flex flex-wrap justify-center gap-4px' },
          row.roles.length
            ? row.roles.map(role =>
                h(
                  'span',
                  { class: 'rd-999px bg-primary-soft px-8px py-2px text-12px text-primary' },
                  role.role_name
                )
              )
            : [h('span', { class: 'text-muted' }, '-')]
        )
    },
    {
      title: '手机号',
      key: 'phone_number',
      minWidth: 130,
      align: 'center',
      titleAlign: 'center',
      render: row => row.phone_number || '-'
    },
    {
      title: '岗位',
      key: 'job_title',
      minWidth: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => row.job_title || '-'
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
      title: '最后登录',
      key: 'login_date',
      minWidth: 170,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('login_date'),
      render: row => (row.login_date ? new Date(row.login_date).toLocaleString('zh-CN') : '-')
    },
    {
      title: '状态',
      key: 'is_active',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('is_active'),
      render: row =>
        h(
          'span',
          {
            class: `rd-999px px-8px text-12px leading-19px ${
              row.is_active ? 'bg-ok-soft text-ok' : 'bg-sunken text-muted'
            }`
          },
          row.is_active ? '启用' : '停用'
        )
    },
    {
      title: '操作',
      key: 'actions',
      width: 126,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h('div', { class: 'flex justify-center gap-2px' }, [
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
              title: actions.isSelf(row)
                ? '不能停用当前登录的账号'
                : row.is_active
                  ? '停用'
                  : '启用',
              onClick: () => actions.onToggleActive(row)
            },
            {
              icon: () =>
                h(SvgIcon, { icon: row.is_active ? 'mdi:account-off-outline' : 'mdi:account-check-outline' })
            }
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
