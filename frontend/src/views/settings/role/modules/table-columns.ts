import { h } from 'vue';
import { NButton } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

type SortKey = 'role_name' | 'role_key' | 'role_sort' | 'status' | 'user_count';

interface ColumnActions {
  rowNumberOf: (rowIndex: number) => number;
  sortOrderOf: (key: SortKey) => 'ascend' | 'descend' | false;
  dataScopeLabel: (value: string) => string;
  onEdit: (row: Api.Role.Role) => void;
  onRemove: (row: Api.Role.Role) => void;
}

/** 角色列表列定义。 */
export function createRoleColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Role.Role>[] {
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
      title: '角色名称',
      key: 'role_name',
      minWidth: 150,
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('role_name'),
      render: row =>
        h('div', { class: 'flex items-center gap-8px' }, [
          h(SvgIcon, {
            icon: row.role_key === 'admin' ? 'mdi:shield-crown-outline' : 'mdi:shield-account-outline',
            class: row.role_key === 'admin' ? 'text-warn' : 'text-primary'
          }),
          h('span', { class: 'font-500 text-ink' }, row.role_name)
        ])
    },
    {
      title: '角色标识',
      key: 'role_key',
      minWidth: 140,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('role_key'),
      render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.role_key)
    },
    {
      title: '排序',
      key: 'role_sort',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('role_sort')
    },
    {
      title: '数据范围',
      key: 'data_scope',
      minWidth: 160,
      align: 'center',
      titleAlign: 'center',
      render: row => actions.dataScopeLabel(row.data_scope)
    },
    {
      title: '用户数',
      key: 'user_count',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('user_count'),
      render: row => h('span', { class: 'tabular-nums' }, row.user_count)
    },
    {
      title: '状态',
      key: 'status',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('status'),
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
      title: '来源',
      key: 'is_builtin',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row => (row.is_builtin ? '内置' : '自建')
    },
    {
      title: '操作',
      key: 'actions',
      width: 104,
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
              type: 'error',
              disabled: row.is_builtin,
              title: row.is_builtin ? '内置角色不能删除' : '删除',
              onClick: () => actions.onRemove(row)
            },
            { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
          )
        ])
    }
  ];
}
