import { h } from 'vue';
import { NButton, NTag, NTooltip } from 'naive-ui';
import SvgIcon from '@/components/common/svg-icon.vue';
import { formatCostAmount, formatDateTime, formatLatencySeconds } from '@/utils/common';

const SCENE_LABELS: Record<string, string> = {
  'ai.parse': '自然语言录入',
  'ai.ask': '问答检索',
  'ai.summarize': '跟进总结',
  'ai.weekly_report': '周期报表',
  'document.structure': '文档结构化',
  'provider.models': '模型刷新',
  general: '通用'
};

const CALL_TYPE_LABELS: Record<Api.Ai.CallLog['call_type'], string> = {
  business: '业务调用',
  test: '测试',
  model_refresh: '模型刷新'
};

export function sceneLabel(scene: string) {
  return SCENE_LABELS[scene] ?? scene;
}

export function callTypeLabel(type: Api.Ai.CallLog['call_type']) {
  return CALL_TYPE_LABELS[type] ?? type;
}

function httpStatusType(status?: number | null): 'success' | 'warning' | 'error' | 'default' {
  if (status == null) return 'default';
  if (status >= 500) return 'error';
  if (status >= 400) return 'warning';
  return 'success';
}

interface CallLogActions {
  rowNumberOf: (index: number) => number;
  fixedActions: boolean;
  showCost: boolean;
  onView: (row: Api.Ai.CallLog) => void;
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

/** 调用记录明细。 */
export function createCallLogColumns(actions: CallLogActions): NaiveUI.TableColumn<Api.Ai.CallLog>[] {
  const columns: NaiveUI.TableColumn<Api.Ai.CallLog>[] = [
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
      title: '调用时间',
      key: 'created_at',
      width: 150,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums text-12px' }, formatDateTime(row.created_at))
    },
    {
      title: '调用用户',
      key: 'user_name',
      width: 100,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('span', { class: 'truncate text-12px text-ink' }, row.user_name || '系统调用')
    },
    {
      title: '场景',
      key: 'usage_scene',
      minWidth: 130,
      align: 'left',
      titleAlign: 'center',
      render: row => h('span', { class: 'truncate text-12px text-ink' }, sceneLabel(row.usage_scene))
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
      render: row => {
        const requestedModel = row.requested_model || row.model || '-';
        const responseModel = row.model && row.model !== requestedModel ? `上游响应模型：${row.model}` : undefined;
        return h(
          'span',
          {
            class: 'font-mono text-12px',
            title: responseModel
          },
          requestedModel
        );
      }
    },
    {
      title: '类型',
      key: 'call_type',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h('div', { class: 'flex flex-col items-center gap-2px' }, [
          h('span', { class: 'text-12px' }, callTypeLabel(row.call_type)),
          row.is_stream
            ? h(NTag, { size: 'tiny', type: 'info', bordered: false }, { default: () => '流式' })
            : null
        ])
    },
    {
      title: 'HTTP',
      key: 'http_status',
      width: 78,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        row.http_status == null
          ? h('span', { class: 'text-muted' }, '-')
          : h(
              NTag,
              {
                size: 'small',
                type: httpStatusType(row.http_status),
                bordered: false
              },
              { default: () => String(row.http_status) }
            )
    },
    {
      title: '状态',
      key: 'success',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row => {
        const tag = h(
          NTag,
          {
            size: 'small',
            bordered: false,
            class: row.success ? '' : 'cursor-help',
            type: row.success ? 'success' : 'error'
          },
          { default: () => (row.success ? '成功' : '失败') }
        );

        if (row.success || !row.error_message) return tag;

        return h(
          NTooltip,
          { placement: 'top', style: { maxWidth: '360px' } },
          { trigger: () => tag, default: () => row.error_message }
        );
      }
    },
    {
      title: '耗时',
      key: 'latency_ms',
      width: 90,
      align: 'center',
      titleAlign: 'center',
      render: row => h('span', { class: 'tabular-nums text-12px' }, formatLatencySeconds(row.latency_ms))
    },
    {
      title: '输入 / 输出 / 总 Token',
      key: 'tokens',
      width: 190,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          { class: 'tabular-nums text-12px' },
          `${row.input_tokens} / ${row.output_tokens} / ${row.total_tokens}`
        )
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
    },
    {
      title: '操作',
      key: 'actions',
      width: 96,
      align: 'center',
      titleAlign: 'center',
      fixed: actions.fixedActions ? 'right' : undefined,
      render: row =>
        h(
          'div',
          { class: 'flex justify-center' },
          actionButton('详情', 'mdi:file-search-outline', () => actions.onView(row))
        )
    }
  ];

  if (actions.showCost) {
    columns.splice(columns.length - 1, 0, {
      title: '费用',
      key: 'cost_amount',
      width: 110,
      align: 'center',
      titleAlign: 'center',
      render: row =>
        h(
          'span',
          {
            class: 'tabular-nums text-12px',
            title: row.cost_currency ? `上游返回币种：${row.cost_currency}` : '上游返回费用'
          },
          formatCostAmount(row.cost_amount, row.cost_currency)
        )
    });
  }

  return columns;
}
