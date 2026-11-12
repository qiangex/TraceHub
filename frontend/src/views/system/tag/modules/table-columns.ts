import { h } from 'vue';
import { NButton } from 'naive-ui';
import SvgIcon from '@/components/common/svg-icon.vue';

interface ColumnActions {
  rowNumberOf: (rowIndex: number) => number;
  sortOrderOf: (key: 'name' | 'color') => 'ascend' | 'descend' | false;
  canEdit: boolean;
  canRemove: boolean;
  onEdit: (row: Api.Tag.ListItem) => void;
  onRemove: (row: Api.Tag.ListItem) => void;
}

/** 标签列表列定义；序号、排序与操作回调由页面注入。 */
export function createTagColumns(actions: ColumnActions): NaiveUI.TableColumn<Api.Tag.ListItem>[] {
  const columns: NaiveUI.TableColumn<Api.Tag.ListItem>[] = [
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
      title: '标签',
      key: 'name',
      minWidth: 160,
      align: 'left',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('name'),
      render: row =>
        h('div', { class: 'flex items-center gap-8px' }, [
          h('span', {
            style: {
              width: '8px',
              height: '8px',
              flex: '0 0 8px',
              borderRadius: '999px',
              background: row.color
            }
          }),
          h('span', { class: 'font-500 text-ink' }, row.name)
        ])
    },
    {
      title: '颜色',
      key: 'color',
      width: 120,
      align: 'center',
      titleAlign: 'center',
      sorter: true,
      sortOrder: actions.sortOrderOf('color'),
      render: row => h('span', { class: 'font-mono text-12px text-muted' }, row.color)
    }
  ];

  if (actions.canEdit || actions.canRemove) {
    columns.push({
      title: '操作',
      key: 'actions',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row => {
        const buttons = [];
        if (actions.canEdit) {
          buttons.push(
            h(
              NButton,
              { size: 'small', quaternary: true, title: '编辑', onClick: () => actions.onEdit(row) },
              { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
            )
          );
        }
        if (actions.canRemove) {
          buttons.push(
            h(
              NButton,
              { size: 'small', quaternary: true, type: 'error', title: '删除', onClick: () => actions.onRemove(row) },
              { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
            )
          );
        }
        return h('div', { class: 'flex justify-center gap-4px' }, buttons);
      }
    });
  }

  return columns;
}
