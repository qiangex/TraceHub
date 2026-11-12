import { h } from 'vue';
import { NButton, NTag } from 'naive-ui';
import SvgIcon from '@/components/common/svg-icon.vue';

const PROVIDER_TYPE_LABELS: Record<Api.Ai.Provider['provider_type'], string> = {
  external: '外部模型',
  local: '本地模型'
};

export function providerTypeLabel(type: Api.Ai.Provider['provider_type']) {
  return PROVIDER_TYPE_LABELS[type] ?? type;
}

interface ProviderActions {
  rowNumberOf: (index: number) => number;
  canEdit: boolean;
  canRemove: boolean;
  fixedActions: boolean;
  onEdit: (row: Api.Ai.Provider) => void;
  onRemove: (row: Api.Ai.Provider) => void;
}

function roleLabel(role: Api.Ai.Provider['role']) {
  if (role === 'default') return '默认';
  if (role === 'fallback') return '备用';
  return '未分配';
}

function actionButton(
  label: string,
  icon: string,
  onClick: () => void,
  type: 'primary' | 'error' = 'primary'
) {
  return h(
    NButton,
    { size: 'small', quaternary: true, type, title: label, onClick },
    {
      icon: () => h(SvgIcon, { icon }),
      default: () => label
    }
  );
}

/** 模型配置列表。 */
export function createProviderColumns(actions: ProviderActions): NaiveUI.TableColumn<Api.Ai.Provider>[] {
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
      title: '配置名称',
      key: 'name',
      minWidth: 180,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex min-w-0 flex-col' }, [
          h('span', { class: 'truncate font-500 text-ink' }, row.name),
          h('span', { class: 'mt-2px truncate font-mono text-11px text-muted' }, row.base_url)
        ])
    },
    {
      title: '类型',
      key: 'provider_type',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          NTag,
          { size: 'small', type: row.provider_type === 'local' ? 'info' : 'default', bordered: false },
          { default: () => providerTypeLabel(row.provider_type) }
        )
    },
    {
      title: '当前模型',
      key: 'current_model',
      minWidth: 180,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        row.current_model
          ? h('span', { class: 'font-mono text-12px text-ink' }, row.current_model)
          : h('span', { class: 'text-muted' }, '未选择')
    },
    {
      title: '角色',
      key: 'role',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          NTag,
          {
            size: 'small',
            bordered: false,
            type: row.role === 'default' ? 'success' : row.role === 'fallback' ? 'warning' : 'default'
          },
          { default: () => roleLabel(row.role) }
        )
    },
    {
      title: '状态',
      key: 'is_active',
      width: 80,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          NTag,
          { size: 'small', bordered: false, type: row.is_active ? 'success' : 'default' },
          { default: () => (row.is_active ? '启用' : '停用') }
        )
    },
    {
      title: '操作',
      key: 'actions',
      width: 180,
      align: 'center',
      titleAlign: 'center',
      fixed: actions.fixedActions ? 'right' : undefined,
      render: row => {
        const actionsList = [];
        if (actions.canEdit) {
          actionsList.push(actionButton('编辑', 'mdi:pencil-outline', () => actions.onEdit(row)));
        }
        if (actions.canRemove) {
          actionsList.push(
            actionButton('删除', 'mdi:trash-can-outline', () => actions.onRemove(row), 'error')
          );
        }
        return h('div', { class: 'flex justify-center gap-2px' }, actionsList);
      }
    }
  ];
}
