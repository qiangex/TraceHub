import { h } from 'vue';
import { NButton } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';

interface ColumnActions {
  onEdit: (row: Api.Tag.ListItem) => void;
  onRemove: (row: Api.Tag.ListItem) => void;
}

/** 标签列表列定义；操作回调由页面注入。 */
export function createTagColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Tag.ListItem>[] {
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
    {
      title: '标签',
      key: 'name',
      minWidth: 160,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex items-center gap-8px' }, [
          h('span', { class: 'size-8px rd-full', style: { background: row.color } }),
          row.name
        ])
    },
    {
      title: '颜色',
      key: 'color',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.color)
    },
    {
      title: '操作',
      key: 'actions',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row =>
        h('div', { class: 'flex justify-center gap-4px' }, [
          h(
            NButton,
            { size: 'small', quaternary: true, title: '编辑', onClick: () => actions.onEdit(row) },
            { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
          ),
          h(
            NButton,
            { size: 'small', quaternary: true, type: 'error', title: '删除', onClick: () => actions.onRemove(row) },
            { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
          )
        ])
    }
  ];
}
