import { h } from 'vue';
import { NButton, NTag } from 'naive-ui';
import SvgIcon from '@/components/custom/svg-icon.vue';
import { formatDateTime } from '@/utils/common';

const PROVIDER_TYPE_LABELS: Record<Api.Ai.Provider['provider_type'], string> = {
  external: '外部模型',
  local: '本地模型',
  magpie: 'Magpie'
};

const SCENE_LABELS: Record<string, string> = {
  'ai.parse': '自然语言录入',
  'ai.ask': '问答检索',
  'ai.summarize': '跟进总结',
  'ai.weekly_report': '周期报表',
  'document.structure': '文档结构化',
  'provider.test_connection': '连接测试',
  'provider.test_chat': '测试对话',
  'provider.models': '模型刷新',
  general: '通用'
};

const CALL_TYPE_LABELS: Record<Api.Ai.CallLog['call_type'], string> = {
  business: '业务调用',
  test: '测试',
  model_refresh: '模型刷新'
};

export function providerTypeLabel(type: Api.Ai.Provider['provider_type']) {
  return PROVIDER_TYPE_LABELS[type] ?? type;
}

export function sceneLabel(scene: string) {
  return SCENE_LABELS[scene] ?? scene;
}

export function callTypeLabel(type: Api.Ai.CallLog['call_type']) {
  return CALL_TYPE_LABELS[type] ?? type;
}

interface ProviderActions {
  rowNumberOf: (index: number) => number;
  canEdit: boolean;
  canRemove: boolean;
  canTest: boolean;
  onEdit: (row: Api.Ai.Provider) => void;
  onRemove: (row: Api.Ai.Provider) => void;
  onSetDefault: (row: Api.Ai.Provider) => void;
  onSetFallback: (row: Api.Ai.Provider) => void;
  onPullModels: (row: Api.Ai.Provider) => void;
  onTestConnection: (row: Api.Ai.Provider) => void;
  onTestChat: (row: Api.Ai.Provider) => void;
}

function roleLabel(role: Api.Ai.Provider['role']) {
  if (role === 'default') return '默认';
  if (role === 'fallback') return '备用';
  return '未分配';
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
      title: '最近测试',
      key: 'last_test_at',
      minWidth: 160,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        if (!row.last_test_at) return h('span', { class: 'text-muted' }, '未测试');
        return h('div', { class: 'flex flex-col items-center text-11px' }, [
          h(
            'span',
            { class: row.last_test_ok ? 'text-ok' : 'text-danger' },
            row.last_test_ok ? '连接正常' : '连接失败'
          ),
          h('span', { class: 'mt-2px tabular-nums text-muted' }, formatDateTime(row.last_test_at))
        ]);
      }
    },
    {
      title: '操作',
      key: 'actions',
      width: 260,
      align: 'center',
      titleAlign: 'center',
      fixed: 'right',
      render: row => {
        const actionsList = [];
        if (actions.canEdit) {
          actionsList.push(
            h(
              NButton,
              { size: 'small', quaternary: true, title: '编辑', onClick: () => actions.onEdit(row) },
              { icon: () => h(SvgIcon, { icon: 'mdi:pencil-outline' }) }
            )
          );
          if (row.role !== 'default') {
            actionsList.push(
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  title: '设为默认',
                  onClick: () => actions.onSetDefault(row)
                },
                { icon: () => h(SvgIcon, { icon: 'mdi:star-outline' }) }
              )
            );
          }
          if (row.role !== 'fallback') {
            actionsList.push(
              h(
                NButton,
                {
                  size: 'small',
                  quaternary: true,
                  title: '设为备用',
                  onClick: () => actions.onSetFallback(row)
                },
                { icon: () => h(SvgIcon, { icon: 'mdi:shield-sync-outline' }) }
              )
            );
          }
        }
        if (actions.canTest) {
          actionsList.push(
            h(
              NButton,
              {
                size: 'small',
                quaternary: true,
                title: '拉取模型',
                onClick: () => actions.onPullModels(row)
              },
              { icon: () => h(SvgIcon, { icon: 'mdi:cloud-download-outline' }) }
            ),
            h(
              NButton,
              {
                size: 'small',
                quaternary: true,
                title: '测试连接',
                onClick: () => actions.onTestConnection(row)
              },
              { icon: () => h(SvgIcon, { icon: 'mdi:lan-connect' }) }
            ),
            h(
              NButton,
              {
                size: 'small',
                quaternary: true,
                title: '测试对话',
                onClick: () => actions.onTestChat(row)
              },
              { icon: () => h(SvgIcon, { icon: 'mdi:message-text-outline' }) }
            )
          );
        }
        if (actions.canRemove) {
          actionsList.push(
            h(
              NButton,
              {
                size: 'small',
                quaternary: true,
                type: 'error',
                title: '删除',
                onClick: () => actions.onRemove(row)
              },
              { icon: () => h(SvgIcon, { icon: 'mdi:trash-can-outline' }) }
            )
          );
        }
        return h('div', { class: 'flex justify-center gap-2px' }, actionsList);
      }
    }
  ];
}

/** 调用记录明细。 */
export function createCallLogColumns(rowNumberOf: (index: number) => number): NaiveUI.TableColumn<Api.Ai.CallLog>[] {
  return [
    {
      title: '序号',
      key: 'index',
      width: 64,
      align: 'center',
      titleAlign: 'center',
      fixed: 'left',
      render: (_row, index) =>
        h('span', { class: 'text-12px tabular-nums text-muted' }, rowNumberOf(index))
    },
    {
      title: '调用时间',
      key: 'created_at',
      width: 150,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums text-12px' }, formatDateTime(row.created_at))
    },
    {
      title: '场景',
      key: 'usage_scene',
      minWidth: 140,
      align: 'left',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex min-w-0 flex-col' }, [
          h('span', { class: 'truncate text-12px text-ink' }, sceneLabel(row.usage_scene)),
          row.user_name
            ? h('span', { class: 'mt-2px truncate text-11px text-muted' }, row.user_name)
            : null
        ])
    },
    {
      title: '模型服务',
      key: 'provider_name',
      minWidth: 150,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex min-w-0 flex-col items-center' }, [
          h('span', { class: 'truncate text-12px text-ink' }, row.provider_name),
          row.fallback_used
            ? h(
                NTag,
                { size: 'tiny', type: 'warning', bordered: false },
                { default: () => `第 ${row.attempt} 次 · 备用` }
              )
            : null
        ])
    },
    {
      title: '模型',
      key: 'model',
      minWidth: 160,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'font-mono text-12px' }, row.model || '-')
    },
    {
      title: '类型',
      key: 'call_type',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row => callTypeLabel(row.call_type)
    },
    {
      title: '状态',
      key: 'success',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          NTag,
          { size: 'small', bordered: false, type: row.success ? 'success' : 'error' },
          { default: () => (row.success ? '成功' : '失败') }
        )
    },
    {
      title: '耗时',
      key: 'latency_ms',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums text-12px' }, `${row.latency_ms} ms`)
    },
    {
      title: '输入 / 输出 Token',
      key: 'tokens',
      width: 150,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('span', { class: 'tabular-nums text-12px' }, `${row.input_tokens} / ${row.output_tokens}`)
    },
    {
      title: '错误摘要',
      key: 'error_message',
      minWidth: 200,
      align: 'left',
      titleAlign: 'center',
      ellipsis: { tooltip: true },
      render: row =>
        row.error_message
          ? h('span', { class: 'text-12px text-danger', title: row.error_message }, row.error_message)
          : h('span', { class: 'text-muted' }, '-')
    }
  ];
}
